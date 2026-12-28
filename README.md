# Software Factory 🏭

**A small team of AI agents that takes an idea to a tested pull request. You stay the boss.**

I am a Senior Business Analyst, not an engineer. I don't write code. I got tired of one AI chat doing everything and marking its own homework, so I split the work the way a real team does: one agent designs, one builds, one reviews, one tests, and a main agent runs the show.

It runs inside [Claude Code](https://code.claude.com/docs). Its first job is my own website, [dharunvincent.com](https://dharunvincent.com).

> **Status:** new. The first job is starting now, so expect changes as it learns.

## How it works

```mermaid
flowchart TD
    A[You write a short brief] --> B[Main agent]
    B --> C[Designer draws it]
    C --> D{You say yes?}
    D --> E[Builder plans, you approve, it builds]
    E --> F[Automatic check: only agreed files changed]
    F --> G[Reviewer checks code it did not write]
    G -->|problems| E
    G --> H[Pull request and preview link]
    H --> I[Tester tries it on real devices]
    I -->|bugs| E
    I --> J{You merge}
    G -.-> L[(Lessons)]
    I -.-> L
    L -.-> B
```

| Agent | Job | What it can't do |
| --- | --- | --- |
| **[Main agent](.claude/skills/factory/SKILL.md)** | Runs the job and reports to you | Write project code, or merge |
| **[Designer](.claude/agents/designer.md)** | Draws the page first | Touch real project files |
| **[Builder](.claude/agents/builder.md)** | Writes simple code with clear comments | Change files that were not agreed |
| **[Reviewer](.claude/agents/reviewer.md)** | Checks every changed line, twice | Edit anything |
| **[Tester](.claude/agents/tester.md)** | Opens the preview on phones, tablets and laptops | Fix anything |

## The ideas behind it

1. **Nobody marks their own homework.** The reviewer never hears the builder's side of the story. It only sees the brief and the code.
2. **Plan first.** Nothing is built until you approve a short plan in plain English.
3. **Rules are checked, not trusted.** [A small script](.claude/skills/factory/check_scope.py) fails the job if a file you did not agree to changes, or if a part you locked moves.
4. **It learns.** Every mistake and bug is written down before it is fixed. Every new job reads that list first.
5. **It knows when to stop.** The same problem gets two tries. Then the factory sends you a Slack message and waits, instead of burning tokens on guesses.
6. **You press the button.** The agents are told never to merge and never to push your project to `main`.

## What you need

1. [Claude Code](https://code.claude.com/docs), and a project on GitHub.
2. The [GitHub command line tool](https://cli.github.com), signed in. The main agent opens the pull request with it.
3. Python 3, for the automatic check.
4. The [Screwdriver](https://github.com/dharunvincent/screwdriver) skill, my coding rules for Claude. The builder and reviewer use it.
5. Nice to have: a preview service such as Netlify, so every pull request gets its own link.
6. Nice to have: Slack, so you get an alert on your phone when the factory needs you.
7. Nice to have: an Android phone or tablet with USB debugging on, and [adb](https://developer.android.com/tools/adb), to test on real devices.

## Set it up

**1. Get the factory.** Run this in your terminal, one time:

```bash
git clone https://github.com/dharunvincent/software-factory ~/software-factory
```

**2. Make your own lessons folder.** All your projects will share it:

```bash
cp -R ~/software-factory/lessons-starter ~/factory-lessons
```

To keep it safe on GitHub, turn it into your own private repo.

**3. Add the factory to your project.** Go to your project folder first:

```bash
mkdir -p .claude .factory
cp -Rn ~/software-factory/.claude/. .claude/
cp ~/software-factory/templates/BRIEF.md ~/software-factory/templates/scope.json .factory/
echo ".factory/" >> .gitignore
```

This will not replace files you already have. If your project already has a `.claude/settings.json`, copy the two lines from ours into yours.

**4. Fill in the brief.** Open `.factory/BRIEF.md` and say what you want. Then list the files the agents may change in `.factory/scope.json`.

**5. Turn on Slack alerts (optional).** Make an [incoming webhook](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/) for the channel you want. It gives you a secret link. Save it on your computer, never in a project:

```bash
mkdir -p ~/.config/software-factory
nano ~/.config/software-factory/slack_webhook
```

Paste the link, save, then test it from your project folder:

```bash
python3 .claude/skills/factory/notify_owner.py "Hello from the factory"
```

In Slack, set that channel to notify you about every new message.

**6. Start it.** Commit your `.gitignore`, open Claude Code in your project, and type:

```
/factory
```

## Good to know

1. **It uses more of your Claude limit than one chat,** because several agents work on each job. The workers run on Sonnet to keep that down. Each worker reads only what it needs, and passed checks are not repeated. You can change the `model` line in each agent file.
2. **The agents follow instructions, not laws.** For real protection, turn on [branch protection](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) for `main` in GitHub.
3. **It is best at small, clear jobs.** A vague brief gives you a vague result, just like with people.
4. **The locked part check is made for web pages.** The agreed files check works on any project.

## Use it, change it, share it

It is free under the [MIT License](LICENSE). If you improve it, open a pull request. If it breaks something, open an issue and tell me what happened.

Built by [Dharun Vincent](https://dharunvincent.com), by directing AI.
