"""The few GitHub calls the gate needs."""

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

API = "https://api.github.com"
PAGE = 100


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

    def comments(self, number: int) -> list[dict]:
        return self._pages(f"issues/{number}/comments")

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

    def _pages(self, path: str) -> list[dict]:
        found: list[dict] = []
        page = 1
        while True:
            items = json.loads(self._send("GET", f"{path}?per_page={PAGE}&page={page}"))
            found.extend(items)
            if len(items) < PAGE:
                return found
            page += 1

    def _over_the_network(self, method: str, path: str, body: dict | None = None, raw: bool = False) -> bytes:
        request = urllib.request.Request(
            f"{API}/repos/{self._repository}/{path}",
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
