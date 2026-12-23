import contextlib
import io
import json
import unittest
import urllib.error

from gate.github import GitHub
from gate.run import LABEL, WORKFLOWS, run
from tests.test_review import A, B, record
from tests.test_settings import GOOD

OWNER = "owner"


class FakeGitHub:
    """Answers like GitHub and remembers what the gate changed."""

    def __init__(self, files=("src/page.txt",), comments=(), labels=(), **pull):
        self.file_list = [{"filename": name} if isinstance(name, str) else name for name in files]
        self.comment_list = [{"user": {"login": who} if who else None, "body": text} for who, text in comments]
        self.labels = list(labels)
        self.pull = {"state": "open", "changed_files": len(self.file_list), "head": {"sha": A}, **pull}
        self.settings = GOOD
        self.statuses = []
        self.broken = None
        self.error = urllib.error.URLError("no connection")

    def send(self, method, path, body=None, raw=False):
        path, _, query = path.partition("?")
        if self.broken == path:
            raise self.error
        if method == "POST" and path.startswith("statuses/"):
            self.statuses.append((path.removeprefix("statuses/"), body))
            return b"{}"
        if method == "POST" and path == "issues/7/comments":
            self.comment_list.append({"user": {"login": WORKFLOWS}, "body": body["body"]})
            return b"{}"
        if method == "DELETE" and path == f"issues/7/labels/{LABEL}":
            if LABEL not in self.labels:
                raise urllib.error.HTTPError(path, 404, "gone", None, None)
            self.labels.remove(LABEL)
            return b"[]"
        if (method, path, raw) == ("GET", "contents/factory.toml", True):
            assert query == "ref=trunk", query
            return self.settings.encode("utf-8")
        pages = {"pulls/7/files": self.file_list, "issues/7/comments": self.comment_list}
        if method == "GET" and path in pages:
            page = int(query.rpartition("page=")[2])
            return json.dumps(pages[path][(page - 1) * 100 : page * 100]).encode()
        if (method, path) == ("GET", "pulls/7"):
            labels = [{"name": name} for name in self.labels]
            base = {"repo": {"default_branch": "trunk"}}
            return json.dumps({**self.pull, "labels": labels, "base": base}).encode()
        raise AssertionError(f"unexpected call: {method} {path}")


def pull_event(action="opened", **extra):
    return {"action": action, "pull_request": {"number": 7, "head": {"sha": A}}, "sender": {"login": OWNER}, **extra}


def approval(commit):
    return f"<!-- gate approval -->\nThe owner approved commit {commit}."


APPROVE = pull_event("labeled", label={"name": LABEL})
COMMENT = {"action": "created", "issue": {"number": 7, "pull_request": {}}}


class Run(unittest.TestCase):
    def go(self, fake, event=None, name="pull_request_target"):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return run(name, event or pull_event(), GitHub("token", "owner/project", fake.send), OWNER, "link")

    def result(self, fake, event=None, name="pull_request_target"):
        self.assertTrue(self.go(fake, event, name))
        commit, status = fake.statuses[-1]
        self.assertEqual((commit, status["context"]), (A, "factory/gate"))
        return status["state"], status["description"]

    def test_a_new_change_waits_for_a_review(self):
        state, message = self.result(FakeGitHub())
        self.assertEqual(state, "failure")
        self.assertIn("No review record", message)

    def test_a_reviewed_change_is_ready(self):
        fake = FakeGitHub(comments=[(OWNER, record())])
        self.assertEqual(self.result(fake, COMMENT, "issue_comment")[0], "success")

    def test_only_the_owners_reviews_count(self):
        for who in ("stranger", WORKFLOWS, None):
            with self.subTest(who=who):
                self.assertEqual(self.result(FakeGitHub(comments=[(who, record())]))[0], "failure")

    def test_a_stranger_can_not_block_with_an_unreadable_record(self):
        fake = FakeGitHub(comments=[(OWNER, record()), ("stranger", record(kind="quick"))])
        self.assertEqual(self.result(fake)[0], "success")

    def test_the_owners_label_approves_the_commit(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.assertEqual(self.result(fake)[0], "failure")
        self.assertEqual(self.result(fake, APPROVE)[0], "success")
        self.assertEqual(self.result(fake, COMMENT, "issue_comment")[0], "success")

    def test_an_approval_ends_when_the_label_goes(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.result(fake, APPROVE)
        fake.labels.clear()
        self.assertEqual(self.result(fake, pull_event("unlabeled"))[0], "failure")

    def test_a_new_commit_cancels_the_approval(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.result(fake, pull_event("synchronize"))
        self.assertEqual(fake.labels, [])
        self.assertEqual(self.result(fake, pull_event("synchronize"))[0], "failure")

    def test_an_approval_names_the_commit_the_owner_saw(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        late = pull_event("labeled", label={"name": LABEL}, pull_request={"number": 7, "head": {"sha": B}})
        self.assertEqual(self.result(fake, late)[0], "failure")

    def test_nobody_else_can_approve(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.assertEqual(self.result(fake, {**APPROVE, "sender": {"login": "stranger"}})[0], "failure")
        self.assertEqual(fake.labels, [])
        text = approval(A)
        for who in ("stranger", OWNER):
            with self.subTest(who=who):
                forged = [(OWNER, record(kind="debate")), (who, text)]
                self.assertEqual(self.result(FakeGitHub(["db/1.sql"], forged, [LABEL]))[0], "failure")

    def test_a_stranger_can_not_bring_back_an_approval(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.assertEqual(self.result(fake, APPROVE)[0], "success")
        fake.labels.clear()
        self.assertEqual(self.result(fake, pull_event("unlabeled"))[0], "failure")
        fake.labels.append(LABEL)
        self.assertEqual(self.result(fake, {**APPROVE, "sender": {"login": "stranger"}})[0], "failure")

    def test_the_newest_approval_counts(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate")), (WORKFLOWS, approval(B))], [LABEL])
        self.assertEqual(self.result(fake, APPROVE)[0], "success")

    def test_other_labels_do_not_approve(self):
        fake = FakeGitHub(["db/1.sql"], [(OWNER, record(kind="debate"))], [LABEL])
        self.assertEqual(self.result(fake, pull_event("labeled", label={"name": "bug"}))[0], "failure")

    def test_moving_a_risky_file_is_risky(self):
        moved = {"filename": "src/1.sql", "previous_filename": "db/1.sql"}
        self.assertIn("debate", self.result(FakeGitHub([moved], [(OWNER, record())]))[1])

    def test_every_page_is_read(self):
        chat = [("stranger", "hello")] * 250
        fake = FakeGitHub(comments=[*chat, (OWNER, record())])
        self.assertEqual(self.result(fake)[0], "success")
        self.assertIn("150 files", self.result(FakeGitHub([f"src/{n}" for n in range(150)]))[1])

    def test_a_failure_blocks_the_merge(self):
        cases = {
            "missing files": FakeGitHub(changed_files=2),
            "no files": FakeGitHub([]),
            "bad settings": FakeGitHub(),
            "no connection": FakeGitHub(comments=[(OWNER, record())]),
        }
        cases["bad settings"].settings = "version = 9"
        cases["no connection"].broken = "issues/7/comments"
        for name, fake in cases.items():
            with self.subTest(name=name):
                self.assertFalse(self.go(fake))
                self.assertEqual([s["state"] for _, s in fake.statuses], ["pending", "error"])

    def test_a_commit_that_arrives_during_the_check_blocks(self):
        fake = FakeGitHub(comments=[(OWNER, record())])

        def send(method, path, body=None, raw=False):
            answer = fake.send(method, path, body, raw)
            if path.startswith("statuses/"):
                fake.pull["head"] = {"sha": B}
            return answer

        with contextlib.redirect_stderr(io.StringIO()):
            github = GitHub("token", "owner/project", send)
            self.assertFalse(run("pull_request_target", pull_event(), github, OWNER, "link"))
        self.assertEqual([(commit, s["state"]) for commit, s in fake.statuses], [(A, "pending"), (A, "error")])

    def test_a_label_that_can_not_be_removed_blocks(self):
        fake = FakeGitHub(["db/1.sql"], labels=[LABEL])
        fake.broken = f"issues/7/labels/{LABEL}"
        fake.error = urllib.error.HTTPError("", 403, "not allowed", None, None)
        self.assertFalse(self.go(fake, pull_event("synchronize")))
        self.assertEqual(fake.statuses[-1][1]["state"], "error")

    def test_a_long_message_is_cut_to_what_github_accepts(self):
        fake = FakeGitHub()
        fake.broken = "pulls/7/files"
        fake.error = urllib.error.URLError("x" * 300)
        self.assertFalse(self.go(fake))
        self.assertEqual(len(fake.statuses[-1][1]["description"]), 140)

    def test_nothing_happens_for_issues_and_closed_pull_requests(self):
        fake = FakeGitHub()
        self.assertTrue(self.go(fake, {"action": "created", "issue": {"number": 7}}, "issue_comment"))
        closed = FakeGitHub(state="closed")
        self.assertTrue(self.go(closed))
        self.assertEqual(fake.statuses + closed.statuses, [])


if __name__ == "__main__":
    unittest.main()
