import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from gate.record import comment_command, main
from gate.review import Review, parse
from tests.test_review import A

LINK = "https://github.com/someone/project/pull/1"
GOOD = ["--commit", A, "--kind", "debate", "--p0", "0", "--p1", "1"]


class Record(unittest.TestCase):
    def run_main(self, *arguments, post=None):
        out, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(errors):
            status = main(arguments, post=post or self.fail_to_post)
        return status, out.getvalue(), errors.getvalue()

    def fail_to_post(self, link, text):
        self.fail("nothing should be posted")

    def test_it_prints_a_record_the_gate_can_read(self):
        status, out, _ = self.run_main(*GOOD)
        self.assertEqual(status, 0)
        self.assertEqual(parse(out), Review(A, "debate", 0, 1, False, "none"))

    def test_risky_and_reason(self):
        _, out, _ = self.run_main(*GOOD, "--risky", "--reason", "effect is unclear")
        self.assertEqual(parse(out), Review(A, "debate", 0, 1, True, "effect is unclear"))

    def test_findings_come_from_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            findings = Path(folder) / "findings.md"
            findings.write_text("السطر 4 is wrong", encoding="utf-8")
            _, out, _ = self.run_main(*GOOD, "--findings", str(findings))
        self.assertIn("السطر 4 is wrong", out)

    def test_it_posts_the_same_text(self):
        posted = []
        status, out, _ = self.run_main(
            *GOOD, "--post", LINK, post=lambda *sent: posted.append(sent)
        )
        self.assertEqual(status, 0)
        self.assertEqual(posted, [(LINK, out)])

    def test_a_mistake_is_explained_and_nothing_is_posted(self):
        for extra, message in [
            (["--risky"], "reason"),
            (["--commit", "abc"], "commit"),
            (["--findings", "no such file"], "no such file"),
        ]:
            with self.subTest(extra=extra):
                status, out, errors = self.run_main(*GOOD, *extra, "--post", LINK)
                self.assertEqual((status, out), (1, ""))
                self.assertIn(message, errors)

    def test_a_failed_post_is_reported(self):
        def broken(link, text):
            raise OSError("no connection")

        status, _, errors = self.run_main(*GOOD, "--post", LINK, post=broken)
        self.assertEqual(status, 1)
        self.assertIn("no connection", errors)
        self.assertIn("Look at the pull request before you try again", errors)

    def test_only_a_pull_request_link_is_accepted(self):
        for link in ["--edit-last", "-R", "1", "main", "", LINK + "/files", LINK + "\n", LINK + " --web"]:
            with self.subTest(link=link):
                status, out, errors = self.run_main(*GOOD, f"--post={link}")
                self.assertEqual((status, out), (1, ""))
                self.assertIn("link", errors)

    def test_the_link_can_not_be_read_as_an_option(self):
        command = comment_command(LINK)
        self.assertEqual(command[-2:], ["--", LINK])


if __name__ == "__main__":
    unittest.main()
