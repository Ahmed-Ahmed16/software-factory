"""Run the gate for one GitHub event and show the result on the pull request."""

import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from gate import settings
from gate.decision import Change, Decision, decide
from gate.github import Comment, GitHub

LABEL = "owner-approved"
# Comments by this account come from workflows in the project itself.
WORKFLOWS = "github-actions[bot]"
APPROVAL = re.compile(r"<!-- gate approval -->\nThe owner approved commit ([0-9a-f]{40})\.")


def run(event_name: str, event: Mapping, github: GitHub, owner: str, link: str) -> bool:
    """Decide and set the status. Return False when the gate itself failed."""
    number = pull_request_number(event)
    if number is None:
        return True
    # Until the end, "pending" stands and the merge stays blocked. An older
    # green result goes first, before anything here can fail.
    if "pull_request" in event and event["pull_request"]["state"] == "open":
        github.set_status(event["pull_request"]["head"]["sha"], "pending", "Checking", link)
    pull = github.pull_request(number)
    if pull["state"] != "open":
        return True
    commit = pull["head"]["sha"]
    github.set_status(commit, "pending", "Checking", link)
    try:
        if event_name == "pull_request_target":
            _follow_approval(event, number, github, owner)
        decision = _decide(number, commit, github, owner)
        github.set_status(commit, "success" if decision.ready else "failure", decision.message, link)
        # Runs of two pull requests can overlap. Looking again after the write
        # means that the one to finish last always sees both.
        _only_one(number, commit, github)
    except (OSError, ValueError, KeyError) as error:
        github.set_status(commit, "error", f"The gate failed: {error}", link)
        print(f"The gate failed: {error!r}", file=sys.stderr)
        return False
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


def _decide(number: int, commit: str, github: GitHub, owner: str) -> Decision:
    branch = github.pull_request(number)["base"]["repo"]["default_branch"]
    rules = settings.load(github.settings_text(branch))
    files = github.files(number)
    comments = github.comments(number)
    events = github.events(number)
    # Read last, so a commit that arrived in the meantime is noticed.
    pull = github.pull_request(number)
    if pull["head"]["sha"] != commit:
        raise ValueError("a new commit arrived during the check")
    _only_one(number, commit, github)
    return decide(
        _change(pull, files), rules, _reviews(comments, owner), _approved(pull, comments, events, owner)
    )


def _only_one(number: int, commit: str, github: GitHub) -> None:
    """Refuse a commit that another open pull request also has.

    GitHub keeps one status for each commit. A clean pull request would turn
    the other one green too, whatever was reported there.
    """
    # GitHub can also list pull requests by commit, but leaves out open ones
    # when the commit is on the main branch already.
    for other in github.open_pull_requests():
        if other["head"]["sha"] == commit and other["number"] != number:
            raise ValueError(f"#{other['number']} has the same commit. Close one, then comment on the other")


def _change(pull: Mapping, files: Sequence[Mapping]) -> Change:
    if len(files) != pull["changed_files"]:
        raise ValueError(f"GitHub listed {len(files)} of {pull['changed_files']} changed files")
    return Change(
        commit=pull["head"]["sha"],
        files=tuple(file["filename"] for file in files),
        old_names=tuple(file["previous_filename"] for file in files if "previous_filename" in file),
    )


def _reviews(comments: Sequence[Comment], owner: str) -> list[str]:
    """Return the owner's comments. Anyone with write access can edit them."""
    trusted = [comment for comment in comments if comment.author == owner]
    if any(comment.edited and comment.editor != owner for comment in trusted):
        raise ValueError("a comment by the owner was edited by somebody else, the owner must save it again")
    return [comment.body for comment in trusted]


def _approved(
    pull: Mapping, comments: Sequence[Comment], events: Sequence[Mapping], owner: str
) -> str | None:
    """Return the commit the owner approved, if the owner set the label that is on now."""
    changes = [event for event in events if event.get("label", {}).get("name") == LABEL]
    if not changes or all(label["name"] != LABEL for label in pull["labels"]):
        return None
    last = changes[-1]
    if last["event"] != "labeled" or not last["actor"] or last["actor"]["login"] != owner:
        return None
    # A note from before this label belongs to an approval that has ended.
    notes = [
        found[1]
        for comment in comments
        if comment.author == WORKFLOWS and not comment.edited and comment.created_at >= last["created_at"]
        if (found := APPROVAL.fullmatch(comment.body.strip().replace("\r\n", "\n")))
    ]
    return notes[-1] if notes else None


def main() -> int:
    repository = os.environ["GITHUB_REPOSITORY"]
    link = f"{os.environ['GITHUB_SERVER_URL']}/{repository}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    github = GitHub(os.environ["GATE_TOKEN"], repository)
    worked = run(os.environ["GITHUB_EVENT_NAME"], event, github, repository.split("/")[0], link)
    return 0 if worked else 1


if __name__ == "__main__":
    sys.exit(main())
