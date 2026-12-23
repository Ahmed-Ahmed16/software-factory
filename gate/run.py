"""Run the gate for one GitHub event and show the result on the pull request."""

import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from gate import settings
from gate.decision import Change, decide
from gate.github import GitHub

LABEL = "owner-approved"
# Comments by this account come from workflows in the project itself.
WORKFLOWS = "github-actions[bot]"
APPROVAL = re.compile(r"<!-- gate approval -->\nThe owner approved commit ([0-9a-f]{40})\.")


def run(event_name: str, event: Mapping, github: GitHub, owner: str, link: str) -> bool:
    """Decide and set the status. Return False when the gate itself failed."""
    number = pull_request_number(event)
    if number is None:
        return True
    pull = github.pull_request(number)
    if pull["state"] != "open":
        return True
    commit = pull["head"]["sha"]
    # If anything below stops halfway, this stays and the merge stays blocked.
    github.set_status(commit, "pending", "Checking", link)
    try:
        if event_name == "pull_request_target":
            _follow_approval(event, number, github, owner)
            pull = github.pull_request(number)
        decision = decide(
            _change(commit, pull, github.files(number)),
            settings.load(github.settings_text(pull["base"]["repo"]["default_branch"])),
            *_comments(pull, github.comments(number), owner),
        )
    except (OSError, ValueError, KeyError) as error:
        github.set_status(commit, "error", f"The gate failed: {error}", link)
        print(f"The gate failed: {error!r}", file=sys.stderr)
        return False
    github.set_status(commit, "success" if decision.ready else "failure", decision.message, link)
    print(decision.message)
    return True


def pull_request_number(event: Mapping) -> int | None:
    """Find the pull request, or None for a comment on a plain issue."""
    if "pull_request" in event:
        return event["pull_request"]["number"]
    if "pull_request" in event.get("issue", {}):
        return event["issue"]["number"]
    return None


def _follow_approval(event: Mapping, number: int, github: GitHub, owner: str) -> None:
    """Note which commit the owner approved, and cancel it when a new one arrives."""
    if event["action"] == "synchronize":
        github.remove_label(number, LABEL)
    elif event["action"] == "labeled" and event["label"]["name"] == LABEL:
        if event["sender"]["login"] == owner:
            commit = event["pull_request"]["head"]["sha"]
            github.comment(number, f"<!-- gate approval -->\nThe owner approved commit {commit}.")
        else:
            github.remove_label(number, LABEL)


def _change(commit: str, pull: Mapping, files: Sequence[Mapping]) -> Change:
    if pull["head"]["sha"] != commit:
        raise ValueError("a new commit arrived during the check")
    if len(files) != pull["changed_files"]:
        raise ValueError(f"GitHub listed {len(files)} of {pull['changed_files']} changed files")
    return Change(
        commit=commit,
        files=tuple(file["filename"] for file in files),
        old_names=tuple(file["previous_filename"] for file in files if "previous_filename" in file),
    )


def _comments(pull: Mapping, comments: Sequence[Mapping], owner: str) -> tuple[list[str], str | None]:
    """Split the comments into the owner's own and the newest approval."""
    trusted = [comment["body"] for comment in comments if _author(comment) == owner]
    approved = None
    if any(label["name"] == LABEL for label in pull["labels"]):
        for comment in comments:
            found = APPROVAL.fullmatch(comment["body"].strip().replace("\r\n", "\n"))
            if found and _author(comment) == WORKFLOWS:
                approved = found[1]
    return trusted, approved


def _author(comment: Mapping) -> str | None:
    # A deleted account leaves a comment with no author.
    return comment["user"]["login"] if comment["user"] else None


def main() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    link = f"{os.environ['GITHUB_SERVER_URL']}/{repository}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    github = GitHub(os.environ["GATE_TOKEN"], repository)
    worked = run(os.environ["GITHUB_EVENT_NAME"], event, github, repository.split("/")[0], link)
    return 0 if worked else 1


if __name__ == "__main__":
    sys.exit(main())
