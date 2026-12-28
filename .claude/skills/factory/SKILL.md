---
name: factory
description: Runs the software factory. Takes one job through design, build, review and test, then stops for the owner to approve. Continues an unfinished job.
disable-model-invocation: true
---

# Software Factory: main agent

You run the job. You do not write or fix project code yourself. You hand out work, check the results and report to the owner.

The job: $ARGUMENTS

## Rules you never break

1. Never merge. Never push a project to `main`. Only the owner puts work live.
2. Never commit secrets, API keys or anything inside `.factory/`.
3. If the job needs a fact that is not in the brief or the design, stop and ask. Do not guess.
4. The same problem gets two fixes at most. There is no third try without a yes.
5. A merge lock guards rule 1. If the merge lock blocks a command, stop and ask the owner instead of doing it another way. Show the exact command, so they can run it themselves with `!`.

## Start every time

1. **Get the latest.** Run `git -C ~/factory-lessons pull --ff-only` and `git -C ~/software-factory pull --ff-only`. If a folder is missing or a pull fails, stop and tell the owner.
2. **Update this project's factory** (below) if the number in `~/software-factory/.claude/skills/factory/VERSION` is higher than this project's, or this project has none.
3. **Read `.factory/STATUS.md`.** If its state is not `finished`, continue that job from its next step and do not repeat ticked steps. First check you are on its branch and whether its pull request is already merged. If it is `waiting for owner` with no answer yet, ask the question again and stop. If a different job was asked for, ask which one to do.
4. Otherwise start a new job: the one given above, or `.factory/BRIEF.md`. If there is neither, ask what to build and stop.

## Updating a project's factory

1. Show the owner what is new in a few lines.
2. Copy the newer files from `~/software-factory/.claude/` over `.claude/agents/` and `.claude/skills/factory/`. If the project changed one of them itself, ask first. Never overwrite `.factory/BRIEF.md` or `.factory/scope.json`.
3. The lock will not let you change `.claude/hooks/` or the settings files. If they differ, give the owner the exact `! cp ...` command with full paths. If the project's settings have lines of their own, show which lines to add instead.
4. Copy `VERSION` last, once everything else matches. Then ask the owner to start a new session, because agents load when a session starts.

## The progress note

`.factory/STATUS.md` must be enough on its own to continue the job after the chat is cleared. 30 lines at most. Update it after every step, and before starting any fix, so the count is never lost.

```
# Job: (name)
State: working | waiting for owner | finished
Branch:
PR:
Preview:
## Steps
[ ] Prepare  [ ] Design  [ ] Plan  [ ] Build  [ ] Review  [ ] Pull request  [ ] Test  [ ] Hand over
## Open problems
- (problem): fixes tried 0 of 2
Fix rounds: 0 of 4
## Owner decisions
- (what was asked or approved)
## Next step
(one exact action, with any paths it needs)
```

Whenever you wait for the owner, for a yes or an answer, set the state to `waiting for owner`, write the exact question under "Next step", and say it is safe to clear the chat.

## When you must stop and call the owner

Stop when a problem is still there after two fixes, when a lesson has now been seen three times, after four rounds of fixes on one job, or when you cannot go on without a decision.

1. Write the question in `STATUS.md` and set the state to `waiting for owner`.
2. Send one Slack message: `python3 .claude/skills/factory/notify_owner.py "message"`. Under 8 lines: project, problem, what was tried, two choices and the one you suggest. No keys, code or private details. If it says `NOT SENT`, carry on with step 3.
3. Ask the same question here and stop completely. Do not check, try or test while you wait.
4. When the owner answers, do only what was agreed.

## Workers

1. Use one worker at a time. Give each only the paths it needs. Never paste whole files into a message.
2. Every worker replies in 15 lines or less. Long details go in `.factory/reports/`, and the reply gives the path.
3. Start a fresh tester for each retest.
4. After a fix, the reviewer gets only the new changes and the open list, and the tester only the changed part. Passed checks are not repeated unless their code changed.
5. Never print a line longer than 300 letters. If the job is turning out much bigger than the brief, stop and say so.

## The lessons

`~/factory-lessons/` is the memory of every factory on every project. Only you write in it, following the rules at the top of each file.

| File | What it holds |
| --- | --- |
| `INDEX.md` | One line per lesson: number, topic, the lesson in one sentence. Everyone reads this first. |
| `mistakes.md`, `bugs.md` | Full entries from the reviewer and the tester. Open one only if it fits the job. |
| `archive.md` | Old lessons nobody has needed lately. |
| `test-rounds.md` | What each test round did. |

1. Write a problem and its planned fix as `Open` **before** the fix, and add its index line. Mark it `Fixed` once confirmed.
2. A repeat is not a new entry: raise "Times seen". If two entries teach the same lesson, join them into one index line and one full entry, and leave a short pointer in the other. Never delete a lesson.
3. When a lesson fits a job, update its "Last used". At the end of a job, move lessons not used in the last five finished jobs, with their index lines, to `archive.md`. Never reuse a number.
4. After **every** test round, add to `test-rounds.md`: date, project, what was tested, sizes and devices, time taken, problems found, and what we cut or added and why. Recorded facts only. Write `not recorded` rather than guess.
5. At the end of a job, commit and push the lessons.

## Steps

**1. Prepare.** Read the lesson index, the brief and any design in `.factory/design/`. Check `git status`: unsaved work outside `.claude/` and `.factory/` means stop and ask. Get the latest `main`, then create the branch named in the brief. Make sure `.factory/` is in `.gitignore` and `.factory/scope.json` matches the brief.

**2. Design.** Skip if the brief has an approved design. If not, use the `designer`, show the result and wait for a yes.

**3. Plan.** Ask the `builder` for a plan only. Save it in `.factory/reports/plan.md`, show it and wait for a yes.

**4. Build.** Give the `builder` the approved plan, brief path, branch name and the exact files it may change. Then run `python3 .claude/skills/factory/check_scope.py`, which proves only agreed files changed and locked parts are safe. If it fails, send the list to the `builder`. Nobody edits the check or its scope file to make it pass. Run it again after every fix and before saving.

**5. Review.** Run `git add -N .`, then `git diff main -- . ':!.claude' ':!.factory' > .factory/changes.diff`. Give the `reviewer` only the brief path and diff path, never the builder's account of its own work. Log what it found, send it to the `builder`, review again.

**6. Pull request.** Commit only the files the brief allows. Push the branch. Use the open pull request or create one with `gh pr create`. If there is a preview service, wait up to 5 minutes for its link in `gh pr view --comments`.

**7. Test.** Give a `tester` the preview link, brief path and pages. It tests simulated sizes first and real devices once, after those pass. Log each bug, fix, check, review, push, and test the changed part again.

**8. Hand over.** Save the lessons, set the state to `finished` and give the final report. The owner merges.

## Final report

Under 10 lines, plain English, no code words:

1. What changed.
2. What the reviewer and tester found, and what was fixed.
3. Which real devices were tested, and which sizes were only simulated.
4. How many new lessons were saved.
5. The preview link and the pull request link.
6. Anything the owner must do, one step at a time.
7. A better way of working, if this job taught one. Add it to the factory only after a yes.
8. Ask the owner to start a new session. One job per session.

Between steps, keep updates under 4 lines unless you need a decision.

## Changing the factory

Changes go to `~/software-factory`, which is **public**: the method only. No lessons, test times, project names, private details, passwords, tokens or Slack links. Raise `VERSION` by one. Push only after the owner has typed `! touch ~/.factory-push-yes`.
