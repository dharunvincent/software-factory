#!/usr/bin/env python3
"""Guard: proves that only the agreed files changed and that locked parts are safe.

Run from the project folder:  python3 .claude/skills/factory/check_scope.py
It reads the rules for the job from .factory/scope.json and never changes a file.
It compares the work in progress with the saved `main` version.
It exits with 0 when everything is fine and 1 when something is not.

What scope.json can hold (see templates/scope.json):
  allowed_files      files this job may change
  locked_parts       parts of a file where only the listed words may change
  keep_blocks        parts of a file that must stay as they are, with new lines only after them
  protected_styles   words that new style rules must not use, for example a header's class name
"""
import json
import re
import subprocess
import sys

SCOPE_FILE = ".factory/scope.json"
# The factory's own files. They are not part of the product.
FACTORY_FOLDERS = (".claude/", ".factory/")
OUTSIDE_CODE = r'<(?:script|link|iframe)\b[^>]*?(?:src|href)=["\'](https?://[^"\']+)'


def stop(reason):
    """End the check as failed. Used when the check itself cannot be done."""
    sys.exit(f"CHECK: FAIL\n{reason}")


def git(*args):
    """Run a git command and return what it prints."""
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if result.returncode != 0:
        stop(f"git {args[0]} did not work: {result.stderr.strip()}")
    return result.stdout


def read_now(path):
    """Return the file as it is now."""
    try:
        with open(path, encoding="utf-8") as file:
            return file.read()
    except OSError as error:
        stop(f"Could not read {path}: {error.strerror}")


def one_line(text):
    """Join all spaces and line breaks, so only real changes count."""
    return re.sub(r"\s+", " ", text).replace("> ", ">").replace(" <", "<").strip()


def cut(text, start, end, path):
    """Return the part of the text from `start` to `end`."""
    begin = text.find(start)
    finish = text.find(end, begin)
    if begin < 0 or finish < 0:
        stop(f"Could not find the part that starts with {start} in {path}")
    return text[begin:finish + len(end)]


def wrong_files(allowed):
    """List changed, new or deleted files that are not on the agreed list."""
    changed = git("diff", "--name-only", "--no-renames", "main").splitlines()
    new = git("ls-files", "--others", "--exclude-standard").splitlines()
    return [
        f"File should not change: {name}" for name in sorted(set(changed + new))
        if name not in allowed and not name.startswith(FACTORY_FOLDERS)
    ]


def locked_part_problems(rule):
    """The old part plus the agreed words must equal the new part."""
    path, problems = rule["file"], []
    expected = one_line(cut(git("show", f"main:{path}"), rule["start"], rule["end"], path))
    for before, after in rule.get("allowed_changes", []):
        if before not in expected:
            problems.append(f"{rule['name']}: words not found in main: {before[:40]}")
        expected = expected.replace(before, after)
    if one_line(cut(read_now(path), rule["start"], rule["end"], path)) != expected:
        problems.append(f"{rule['name']}: a change that was not agreed, or a missing one")
    return problems


def keep_block_problems(rule):
    """Everything that was in the block must still be there, unchanged."""
    path = rule["file"]
    old = cut(git("show", f"main:{path}"), rule["start"], rule["end"], path)
    if old[: -len(rule["end"])].rstrip() not in read_now(path):
        return [f"{rule['name']}: the existing lines were changed"]
    return []


def protected_style_problems(rule):
    """New lines inside style blocks must not use the protected names."""
    path = rule["file"]
    find_styles = re.compile(r"<style[^>]*>(.*?)</style>", re.S)
    old_lines = set("\n".join(find_styles.findall(git("show", f"main:{path}"))).splitlines())
    new_lines = "\n".join(find_styles.findall(read_now(path))).splitlines()
    for line in new_lines:
        if line not in old_lines and any(word in line for word in rule["words"]):
            return [f"{path}: a new style touches a protected part: {line.strip()[:60]}"]
    return []


def new_outside_code(path):
    """List outside scripts, styles and frames that main does not already use."""
    saved = git("ls-tree", "--name-only", "main", path).strip()
    old = set(re.findall(OUTSIDE_CODE, git("show", f"main:{path}"))) if saved else set()
    now = set(re.findall(OUTSIDE_CODE, read_now(path)))
    return [f"New outside code in {path}: {link}" for link in sorted(now - old)]


def main():
    try:
        scope = json.loads(read_now(SCOPE_FILE))
    except json.JSONDecodeError as error:
        stop(f"{SCOPE_FILE} is not valid: {error}")

    allowed = scope["allowed_files"]
    problems = wrong_files(set(allowed))
    for rule in scope.get("locked_parts", []):
        problems += locked_part_problems(rule)
    for rule in scope.get("keep_blocks", []):
        problems += keep_block_problems(rule)
    for rule in scope.get("protected_styles", []):
        problems += protected_style_problems(rule)

    deleted = set(git("diff", "--name-only", "--diff-filter=D", "main").splitlines())
    changed_or_new = set(git("diff", "--name-only", "main").splitlines()
                         + git("ls-files", "--others", "--exclude-standard").splitlines())
    for path in sorted(changed_or_new - deleted):
        if path in allowed and path.endswith(".html"):
            problems += new_outside_code(path)

    if problems:
        print("CHECK: FAIL")
        for number, problem in enumerate(problems, 1):
            print(f"{number}. {problem}")
        sys.exit(1)
    print("CHECK: PASS. Only agreed files changed, and locked parts are safe.")


if __name__ == "__main__":
    main()
