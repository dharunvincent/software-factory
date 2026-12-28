#!/usr/bin/env python3
"""MERGE LOCK: only the owner puts work live, by hand, on the GitHub page.

Claude Code runs this before every tool call (PreToolUse, matcher "*", see
.claude/settings.json). Exit 0 lets the call go on to the normal permission
rules. Exit 2 blocks it, and the text on stderr is shown to the agent.

It blocks:
  * merging any pull request (gh pr merge, auto merge, gh api writes, curl)
  * pushing or merging to main, including a plain "git push" while on main
  * clicking, typing or running scripts through browser and screen tools
  * any change to this hook or to the Claude settings files

The only ways to push to main:
  * factory-lessons: always allowed
  * software-factory: only for 10 minutes after the OWNER types this in Claude Code:
        ! touch ~/.factory-push-yes

Agents must not change or turn off this file. The owner edits it by hand.
If anything goes wrong inside this script, the call is blocked.

Limit: it reads commands as text. It cannot see inside a script file that a
command runs. It is a strong guard rail, not a wall.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time

APPROVAL = os.path.expanduser("~/.factory-push-yes")
APPROVAL_SECONDS = 600
OWNER_URL = r"(https://github\.com/|git@github\.com:)dharunvincent/{}(\.git)?/?$"
MAIN = ("main", "master")

# Files an agent may read but never change.
PROTECTED = re.compile(r"\.claude/(hooks|settings)|merge_lock|factory-push-yes|disableAllHooks", re.I)
CLAUDE_FOLDER = re.compile(r"(^|/)\.claude(/\*?)?$", re.I)
CHANGES_FILES = {"rm", "mv", "cp", "rsync", "ln", "chmod", "chown", "truncate", "tee",
                 "sed", "dd", "install", "unlink", "ditto"}
ONLY_READS = {"cat", "ls", "grep", "head", "tail", "wc", "diff", "cmp", "stat", "file",
              "shasum", "echo", "cd"}
SAFE_GIT = {"status", "diff", "log", "show", "add", "commit", "ls-files", "check-ignore"}

# Text that means "this code pushes or merges", used where we cannot parse it.
RISKY = re.compile(r"gh\W+pr\W+merge|git\b[^\n;|&]{0,80}\b(push|merge)\b|mergePullRequest|"
                   r"enablePullRequestAutoMerge|/pulls/\d+/merge", re.I)
CODE_RUNNERS = re.compile(r"^(python[\d.]*|node|ruby|perl|bash|sh|zsh)$")


class Blocked(Exception):
    """The reason a call is not allowed."""


def git_out(folder, *args):
    """Ask git a read-only question. An empty string means no answer."""
    result = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, timeout=10)
    return result.stdout.strip() if result.returncode == 0 else ""


def approved():
    try:
        return 0 <= time.time() - os.path.getmtime(APPROVAL) < APPROVAL_SECONDS
    except OSError:
        return False


def is_repo(urls, name):
    return bool(urls) and all(re.match(OWNER_URL.format(name), url) for url in urls)


def push_urls(folder, remote):
    if "/" in remote or ":" in remote:
        return [remote]
    return git_out(folder, "remote", "get-url", "--push", "--all", remote).splitlines()


def check_push(args, folder, switched_to):
    words, flags, skip = [], [], False
    for arg in args:
        if skip:
            skip = False
        elif arg in ("-o", "--push-option", "--receive-pack", "--exec"):
            skip = True
        elif arg.startswith("-"):
            flags.append(arg)
        else:
            words.append(arg)
    if any(flag.startswith("--repo") for flag in flags):
        raise Blocked("git push --repo hides the target")

    branch = switched_to or git_out(folder, "symbolic-ref", "--short", "HEAD")
    remote = words[0] if words else (
        git_out(folder, "config", f"branch.{branch}.pushRemote")
        or git_out(folder, "config", "remote.pushDefault")
        or git_out(folder, "config", f"branch.{branch}.remote")
        or "origin")
    urls = push_urls(folder, remote)
    if not urls:
        raise Blocked("cannot tell which repo this pushes to")
    if is_repo(urls, "factory-lessons"):
        return

    to_main = bool({"--all", "--mirror", "--branches"} & set(flags))
    specs = words[1:]
    for spec in specs:
        source, _, target = spec.lstrip("+").partition(":")
        target = target or source
        if target == "HEAD" or target == "@":
            target = branch
        target = target.removeprefix("refs/heads/")
        if target in MAIN or not target or "*" in target or "$" in target:
            to_main = True
    if not specs:
        on_main = branch in MAIN or git_out(folder, "symbolic-ref", "--short", "HEAD") in MAIN
        upstream = git_out(folder, "config", f"branch.{branch}.merge").removeprefix("refs/heads/")
        configured = git_out(folder, "config", "--get-all", f"remote.{remote}.push")
        matching = git_out(folder, "config", "push.default") == "matching"
        to_main = to_main or on_main or upstream in MAIN or matching or bool(configured)

    if not to_main:
        return
    if is_repo(urls, "software-factory"):
        if approved():
            return
        raise Blocked("software-factory main needs the owner's yes: the owner types "
                      "! touch ~/.factory-push-yes")
    raise Blocked("pushing to main is the owner's job")


def check_git(argv, folder, switched_to):
    """Check one git command. Returns the branch it switches to, if any."""
    rest = argv[1:]
    while rest and rest[0].startswith("-"):
        option = rest.pop(0)
        if option == "-C" and rest:
            path = rest.pop(0)
            folder = None if folder is None or "$" in path else os.path.join(folder, os.path.expanduser(path))
        elif option == "-c" and rest:
            if re.match(r"(alias|url|remote|push|branch)\.", rest.pop(0), re.I):
                raise Blocked("git -c may not change aliases, remotes or push settings")
        elif option.startswith(("--git-dir", "--work-tree")):
            folder = None
    if not rest:
        return switched_to
    command, args = rest[0], rest[1:]

    if command in ("checkout", "switch"):
        names = [a for a in args if not a.startswith("-")]
        return names[0] if names and "--" not in args else switched_to
    if command == "clean" and any(re.match(r"-[a-zA-Z]*[xX]", a) for a in args):
        raise Blocked("git clean -x would delete the lock")
    if command == "config" and not {"--get", "--get-all", "--get-regexp", "--list", "-l"} & set(args):
        keys = [a for a in args if re.match(r"(alias|url|remote|push|branch)\.|core\.hookspath", a, re.I)]
        if keys and len([a for a in args if not a.startswith("-")]) > 1:
            raise Blocked("changing git aliases, remotes or push settings")
    alias = git_out(folder or ".", "config", f"alias.{command}")
    if alias.startswith("!") or re.search(r"\b(push|merge)\b", alias):
        raise Blocked(f"git alias '{command}' can push or merge")

    pushes = command in ("push", "send-pack") or (command == "subtree" and "push" in args)
    if not pushes and command not in ("merge", "pull"):
        return switched_to
    if folder is None or not git_out(folder, "rev-parse", "--git-dir"):
        raise Blocked(f"cannot tell which repo this git {command} works on")
    if command == "push":
        check_push(args, folder, switched_to)
    elif pushes:
        raise Blocked(f"git {command} can push around the lock")
    else:
        branch = switched_to or git_out(folder, "symbolic-ref", "--short", "HEAD")
        urls = push_urls(folder, "origin")
        if branch not in MAIN or is_repo(urls, "factory-lessons"):
            return switched_to
        names = [a for a in args if not a.startswith("-")]
        if command == "merge" and not ({"--abort", "--quit"} & set(args)
                                       or ("--ff-only" in args and names == [f"origin/{branch}"])):
            raise Blocked("merging into main is the owner's job")
        if command == "pull" and any(name != branch for name in names[1:]):
            raise Blocked("pulling another branch into main is a merge")
    return switched_to


def check_gh(argv):
    args = argv[1:]
    words = [a for a in args if not a.startswith("-")]
    if "pr" in words and "merge" in words:
        raise Blocked("only the owner merges, by hand, on the GitHub page")
    if words[:2] == ["repo", "sync"] or words[:1] in (["alias"], ["extension"]):
        raise Blocked(f"gh {' '.join(words[:2])} can get around the lock")
    if words[:1] != ["api"]:
        return
    method = ""
    for i, arg in enumerate(args):
        found = re.match(r"(?:-X|--method=?)(.*)", arg)
        if found:
            method = (found.group(1) or "".join(args[i + 1:i + 2])).lstrip("=").upper()
    sends = any(re.match(r"-[fF]|--field|--raw-field|--input", a) for a in args)
    if "graphql" in words:
        if any("mutation" in a or "=@" in a or a.startswith("--input") for a in args):
            raise Blocked("gh api graphql may only read")
    elif method not in ("", "GET") or (sends and method != "GET"):
        raise Blocked("gh api may only read")


def check_segment(argv, folder, switched_to):
    """Check one simple command. Returns the folder and branch for the next one."""
    name = os.path.basename(argv[0])
    args = argv[1:]
    if name in ("cd", "pushd"):
        path = os.path.expanduser(args[-1]) if args else os.path.expanduser("~")
        folder = None if folder is None or "$" in path or path == "-" else os.path.join(folder, path)
        return folder, None

    in_claude = folder is not None and "/.claude" in folder
    if name in CHANGES_FILES and (in_claude or any(CLAUDE_FOLDER.search(a) for a in args)):
        raise Blocked("the .claude folder holds the lock")

    if name == "git":
        if any(CLAUDE_FOLDER.search(a) for a in args) and {"checkout", "restore", "rm", "mv", "reset", "stash"} & set(args):
            raise Blocked("that git command can undo the lock")
        return folder, check_git(argv, folder, switched_to)
    if name == "gh":
        check_gh(argv)
    elif name in ("bash", "sh", "zsh") and any(re.match(r"-\w*c$", a) for a in args):
        for i, arg in enumerate(args[:-1]):
            if re.match(r"-\w*c$", arg):
                check_command(args[i + 1], folder)
    elif name == "eval":
        check_command(" ".join(args), folder)
    elif CODE_RUNNERS.match(name) and {"-c", "-e"} & set(args) and RISKY.search(" ".join(args)):
        raise Blocked("code that pushes or merges")
    elif name in ("curl", "wget") and any("github.com" in a for a in args):
        if any(re.match(r"-X|-d|-F|-T|--data|--form|--json|--request|--upload|--post|--method", a) for a in args):
            raise Blocked("writing to GitHub directly")
    elif name == "osascript" and re.search(r"chrome|safari|github|system events", " ".join(args), re.I):
        raise Blocked("scripting the browser or screen")
    elif name == "adb" and any("github.com" in a for a in args):
        raise Blocked("opening GitHub on a device")
    elif name not in ("echo", "grep", "rg") and {"git", "gh"} & {os.path.basename(a) for a in args} \
            and {"push", "merge"} & set(args):
        raise Blocked("git or gh started through another program")
    return folder, switched_to


def split_commands(text):
    """Split shell text into simple commands, keeping quoted text whole."""
    lexer = shlex.shlex(text.replace("\\\n", " "), posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    part = []
    for token in lexer:
        if token and set(token) <= set("();|&\n"):
            yield part
            part = []
        else:
            part.append(token)
    yield part


def without_redirects(part):
    """Drop "2>&1", "> file" and the like, so they are not read as arguments."""
    argv, skip = [], False
    for token in part:
        if skip:
            skip = False
        elif token and set(token) <= set("<>&") and set(token) & set("<>"):
            skip = True
            if argv and argv[-1].isdigit():
                argv.pop()
        else:
            argv.append(token)
    return argv


def check_command(command, folder):
    # Heredoc bodies are data, unless a program that runs code reads them.
    heredoc = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(.*?)\n[ \t]*\2(?=\n|$)", re.S)
    for found in heredoc.finditer(command):
        line = command[:found.start()].split("\n")[-1] + found.group(3)
        words = re.findall(r"[\w.]+", line)
        if any(CODE_RUNNERS.match(w) for w in words):
            body = found.group(4)
            if RISKY.search(body) or PROTECTED.search(body):
                raise Blocked("a script that pushes, merges or touches the lock")
    command = heredoc.sub(lambda f: f.group(3), command)

    try:
        parts = [p for p in split_commands(command) if p]
    except ValueError:
        if RISKY.search(command) or PROTECTED.search(command):
            raise Blocked("could not read this command safely")
        return

    switched_to = None
    touches_lock = bool(PROTECTED.search(command))
    for part in parts:
        for token in part:
            if ("$(" in token or "`" in token) and RISKY.search(token):
                raise Blocked("a push or merge hidden inside another command")
        argv = [t.strip("`") for t in without_redirects(part)]
        while argv and (re.match(r"\w+=", argv[0]) or argv[0] in
                        ("$", "{", "!", "if", "then", "else", "do", "while", "time", "nohup",
                         "exec", "command", "env", "sudo")):
            argv.pop(0)
        if not argv:
            continue
        if touches_lock:
            check_lock_safe(part, argv)
        folder, switched_to = check_segment(argv, folder, switched_to)


def check_lock_safe(part, argv):
    """A command that names the lock may only read it or commit it."""
    for i, token in enumerate(part[:-1]):
        if token.startswith(">") and PROTECTED.search(part[i + 1]):
            raise Blocked("writing to the lock or the settings")
    name = os.path.basename(argv[0])
    words = [a for a in argv[1:] if not a.startswith("-")]
    reads = name in ONLY_READS or (name == "git" and SAFE_GIT & set(words[:3]))
    if not reads and PROTECTED.search(" ".join(argv)):
        raise Blocked("the lock and the settings can only be read")


def check_tool(tool, data, folder):
    if tool == "Bash" or tool == "Monitor":
        check_command(data.get("command", ""), folder)
    elif tool in ("Edit", "Write", "NotebookEdit"):
        path = os.path.realpath(data.get("file_path") or data.get("notebook_path") or "")
        if re.search(r"/\.claude/(hooks(/|$)|settings[^/]*\.json$)|/merge_lock\.py$|/\.factory-push-yes$",
                     path, re.I):
            raise Blocked("only the owner changes the lock and the settings")
    elif re.search(r"mcp__.*(claude-in-chrome|claude_browser|computer)", tool, re.I):
        action = tool.rsplit("__", 1)[-1]
        looking = {"screenshot", "zoom", "wait", "scroll", "scroll_to", "cursor_position"}
        if action == "computer" and data.get("action") in looking:
            return
        if re.search(r"^(computer|browser_batch|form_input|javascript_tool|file_upload|upload_image|shortcuts_execute)$"
                     r"|click|type|key|drag|mouse|batch|open_application|clipboard|computer_(?!screenshot)", action):
            raise Blocked("agents may look at the browser, not click or type in it")
    elif re.search(r"mcp__.*github.*(merge|push|create_or_update|delete|update_ref)", tool, re.I):
        raise Blocked("GitHub connector writes are blocked")


def main():
    try:
        call = json.load(sys.stdin)
        check_tool(call["tool_name"], call.get("tool_input") or {}, call.get("cwd") or os.getcwd())
    except Blocked as reason:
        print(f"MERGE LOCK: {reason}. Do not try another way; tell the owner.", file=sys.stderr)
        sys.exit(2)
    except Exception as error:  # A broken check must block, never allow.
        print(f"MERGE LOCK: blocked because the check failed ({error!r}).", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
