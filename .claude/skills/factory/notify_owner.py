#!/usr/bin/env python3
"""Send the owner one short Slack message when the factory is stuck.

Use:  python3 .claude/skills/factory/notify_owner.py "message"

The Slack webhook link is a secret, so it lives outside every project, in:
  ~/.config/software-factory/slack_webhook
It exits with 0 when Slack accepted the message and 1 when it did not.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

WEBHOOK_FILE = Path.home() / ".config" / "software-factory" / "slack_webhook"
SLACK_ADDRESS = "https://hooks.slack.com/"
LONGEST_MESSAGE = 1500  # Keeps the alert easy to read on a phone.


def main():
    message = " ".join(sys.argv[1:]).strip()
    if not message:
        sys.exit("NOT SENT: there was no message")
    if not WEBHOOK_FILE.is_file():
        sys.exit(f"NOT SENT: Slack is not set up. Save the webhook link in {WEBHOOK_FILE}")

    link = WEBHOOK_FILE.read_text(encoding="utf-8").strip()
    # Never print the link: anyone who has it can post to the channel.
    if not link.startswith(SLACK_ADDRESS):
        sys.exit("NOT SENT: the saved link is not a Slack webhook")

    request = urllib.request.Request(
        link,
        data=json.dumps({"text": message[:LONGEST_MESSAGE]}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15):
            print("SENT")
    except urllib.error.HTTPError as error:
        sys.exit(f"NOT SENT: Slack answered with error {error.code}")
    except urllib.error.URLError:
        sys.exit("NOT SENT: could not reach Slack")


if __name__ == "__main__":
    main()
