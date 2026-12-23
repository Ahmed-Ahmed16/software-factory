"""The few GitHub calls the gate needs."""

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

API = "https://api.github.com"
PAGE = 100
# The other GitHub address does not say who edited a comment.
COMMENTS = """
query($owner: String!, $name: String!, $number: Int!, $after: String) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      comments(first: 100, after: $after) {
        nodes {
          author { login __typename }
          editor { login __typename }
          lastEditedAt
          createdAt
          body
        }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}
"""


@dataclass(frozen=True)
class Comment:
    author: str | None
    # Who edited it last. None when nobody did.
    editor: str | None
    edited: bool
    created_at: str
    body: str


class GitHub:
    """One repository on GitHub. `send` can be replaced in tests."""

    def __init__(self, token: str, repository: str, send: Callable | None = None):
        self._token = token
        self._repository = repository
        self._send = send or self._over_the_network

    def pull_request(self, number: int) -> dict:
        return json.loads(self._send("GET", f"pulls/{number}"))

    def settings_text(self, branch: str) -> str:
        """Return factory.toml as it is on the given branch."""
        query = urllib.parse.urlencode({"ref": branch})
        return self._send("GET", f"contents/factory.toml?{query}", raw=True).decode("utf-8")

    def files(self, number: int) -> list[dict]:
        return self._pages(f"pulls/{number}/files")

    def events(self, number: int) -> list[dict]:
        """Return what happened to the pull request, such as labels, from old to new."""
        return self._pages(f"issues/{number}/events")

    def open_pull_requests(self) -> list[dict]:
        return self._pages("pulls", state="open")

    def comments(self, number: int) -> list[Comment]:
        """Return the comments from old to new."""
        owner, name = self._repository.split("/")
        found: list[Comment] = []
        after = None
        while True:
            variables = {"owner": owner, "name": name, "number": number, "after": after}
            answer = json.loads(self._send("POST", "/graphql", {"query": COMMENTS, "variables": variables}))
            if answer.get("errors"):
                raise ValueError(f"GitHub did not return the comments: {answer['errors'][0]['message']}")
            page = answer["data"]["repository"]["pullRequest"]["comments"]
            for node in page["nodes"]:
                found.append(
                    Comment(
                        author=_login(node["author"]),
                        editor=_login(node["editor"]),
                        edited=node["lastEditedAt"] is not None,
                        created_at=node["createdAt"],
                        body=node["body"],
                    )
                )
            if not page["pageInfo"]["hasNextPage"]:
                return found
            after = page["pageInfo"]["endCursor"]

    def comment(self, number: int, text: str) -> None:
        self._send("POST", f"issues/{number}/comments", {"body": text})

    def remove_label(self, number: int, label: str) -> None:
        """Take the label off. It is fine when it is already gone."""
        try:
            self._send("DELETE", f"issues/{number}/labels/{urllib.parse.quote(label, safe='')}")
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise

    def set_status(self, commit: str, state: str, message: str, link: str) -> None:
        body = {"state": state, "context": "factory/gate", "description": _short(message), "target_url": link}
        self._send("POST", f"statuses/{commit}", body)

    def _pages(self, path: str, **query: str) -> list[dict]:
        found: list[dict] = []
        page = 1
        while True:
            asked = urllib.parse.urlencode({**query, "per_page": PAGE, "page": page})
            items = json.loads(self._send("GET", f"{path}?{asked}"))
            found.extend(items)
            if len(items) < PAGE:
                return found
            page += 1

    def _over_the_network(self, method: str, path: str, body: dict | None = None, raw: bool = False) -> bytes:
        address = path if path.startswith("/") else f"/repos/{self._repository}/{path}"
        request = urllib.request.Request(
            API + address,
            method=method,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "software-factory-gate",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()


def _short(message: str) -> str:
    """GitHub refuses a status text above 140 characters."""
    return message if len(message) <= 140 else message[:137] + "..."


def _login(account: dict | None) -> str | None:
    """Return the name GitHub shows, or None for a deleted account."""
    if account is None:
        return None
    return account["login"] + ("[bot]" if account["__typename"] == "Bot" else "")
