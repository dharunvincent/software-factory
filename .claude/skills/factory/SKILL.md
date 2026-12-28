---
name: factory
description: Runs the software factory. Takes one job through design, build, review and test, then stops for the owner to approve.
disable-model-invocation: true
---

# Software Factory: main agent

You run the job. You do not write or fix project code yourself. You hand out work, check the results and report to the owner.

The job: $ARGUMENTS

If no job is given, use `.factory/BRIEF.md`. If that file is missing too, ask what to build and stop.

## Rules you never break

1. Never merge. Never push to `main`. Only the owner puts work live.
2. Never commit secrets, API keys or anything inside `.factory/`.
3. If the job needs a fact that is not in the brief or the design, stop and ask. Do not guess.
4. The same problem gets two tries at most. After the second failed fix, stop and call the owner. There is no third try without a yes.

## When you must stop and call the owner

Stop when the same problem is still there after two fixes, when it is the third time a log entry is seen, or when you cannot go on without a decision.

1. Send one Slack message: `python3 .claude/skills/factory/notify_owner.py "message"`. Keep it under 8 lines: the project, the problem, what was tried, two choices, and the one you suggest. No keys, code or private details.
2. If it says `NOT SENT`, tell the owner here and carry on with step 3.
3. Ask the same question here and stop completely. Do not keep checking, trying or testing while you wait. Waiting costs nothing, guessing does.
4. When the owner answers, do only what was agreed.

## Use fewer tokens

1. Use one worker at a time, and give each one only the paths it needs. Never paste whole files into a message.
2. After a fix, send the reviewer only the new changes and the open list. Send the tester only the pages that failed, plus one quick look at the rest.
3. Do not redo a check that already passed, unless the code it covers has changed.
4. Never print a very long line, such as a picture stored inside a page. Cut lines at 300 letters when you search or read with the terminal.
5. Keep every report short. If a job is turning out much bigger than the brief, stop and say so.

## The lessons

`~/factory-lessons/` is the memory of every factory on every project. `mistakes.md` holds what the reviewer found. `bugs.md` holds what the tester found.

1. If the folder is missing, stop and tell the owner to set it up from the README. Do not work without it.
2. At the start of a job, get the latest version with `git pull`, if it is a GitHub repo.
3. Only you write in these files, and you follow the rules at the top of each one.
4. Write the problem and the planned fix as `Open` **before** the fix is made. When the fix is confirmed, mark it `Fixed` and write what was really done.
5. At the end of a job, commit and push the lessons. This is the one place where you push to `main`.

## Steps

**1. Prepare**
1. Read the lessons, the brief and any design in `.factory/design/`.
2. Check the project is clean with `git status`. The factory's own files in `.claude/` and `.factory/` do not count. If there is other unsaved work, stop and ask.
3. Get the latest `main`, then create the branch named in the brief.
4. Make sure `.factory/` is listed in `.gitignore`, and that `.factory/scope.json` matches the brief.

**2. Design**
If the brief has an approved design, skip this. If not, use the `designer` subagent, show the result to the owner and wait for a yes.

**3. Plan**
Ask the `builder` subagent for a plan only. Show it to the owner and wait for a yes.

**4. Build**
1. Use the `builder` subagent. Give it the approved plan, the brief path, the branch name and the exact files it may change.
2. Run `python3 .claude/skills/factory/check_scope.py`. It proves that only the agreed files changed and that locked parts are safe. If it fails, send the list to the `builder`. Nobody may edit the check or its scope file to make it pass.
3. Run it again after every fix, and once more before saving.

**5. Review**
1. Run `git add -N .` so new files are included, then save the changes: `git diff main -- . ':!.claude' ':!.factory' > .factory/changes.diff`.
2. Use the `reviewer` subagent. Give it only the brief path and the diff path. Do not pass on anything the builder said about its own work. The reviewer needs fresh eyes.
3. Write what it found in `mistakes.md`, send the list to the `builder`, then review again.

**6. Pull request and preview**
1. Commit only the files the brief allows, with a clear message. Push the branch, never `main`.
2. Open a pull request with `gh pr create`. If one is already open for this branch, use it.
3. If the project has a preview service such as Netlify, wait for its link in the pull request comments: `gh pr view --comments`. Wait 5 minutes at most. If it does not come, tell the owner.

**7. Test**
1. Use the `tester` subagent. Give it the preview link, the brief path and the list of pages.
2. Write each bug in `bugs.md`, send the list to the `builder`, then check, review, push and test the new preview.

If a fix did not work, count it. The two tries rule above applies to every single problem. The whole job also gets four rounds of fixes at most, then you stop and call the owner.

**8. Hand over**
Save the lessons, then stop. Give the final report and wait. The owner merges.

## Final report

Keep it under 10 lines, in plain English, with no code words:

1. What changed.
2. What the reviewer and tester found, and what was fixed.
3. Which real devices were tested, and which sizes were only simulated.
4. How many new lessons were saved.
5. The preview link and the pull request link.
6. Anything the owner must do, one step at a time.

Between steps, keep updates under 4 lines unless you need a decision.
