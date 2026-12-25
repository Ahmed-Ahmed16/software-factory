import unittest

from gate.decision import Change, decide
from gate.settings import Settings
from tests.test_review import A, B, record

CODE = ("src/page.txt",)
RISKY = ("db/001.sql",)
DOCS = ("README.md",)
DEBATE = record(kind="debate")


def outcome(files, comments=(), approved=None, *, old_names=(), default_level=3, risky_review="debate"):
    settings = Settings(
        default_level=default_level,
        risky_review=risky_review,
        local_check="run checks",
        ci_checks=("check",),
        max_files=3,
        generated=("icons/**",),
        docs=("**/*.md",),
        risky=("db/**", "AGENTS.md"),
    )
    return decide(Change(A, files, old_names), settings, comments, approved)


class Decide(unittest.TestCase):
    def ready(self, decision, message):
        self.assertTrue(decision.ready, decision.message)
        self.assertIn(message, decision.message)

    def waits(self, decision, message):
        self.assertFalse(decision.ready, decision.message)
        self.assertIn(message, decision.message)

    def test_docs_need_nothing(self):
        self.ready(outcome(DOCS), "Docs")

    def test_other_code_needs_one_review(self):
        self.waits(outcome(CODE), "No review record")
        self.ready(outcome(CODE, [record()]), "Level 3")
        self.ready(outcome(CODE, [DEBATE]), "Level 3")

    def test_the_review_must_cover_the_newest_commit(self):
        self.waits(outcome(CODE, [record(commit=B)]), "No review record")

    def test_open_problems_block_every_level(self):
        for files in (CODE, RISKY):
            for problem in ({"p0": "1"}, {"p1": "1"}):
                with self.subTest(files=files, problem=problem):
                    comments = [record(kind="debate", **problem)]
                    self.waits(outcome(files, comments, A), "open P0")

    def test_a_clean_review_does_not_cancel_a_reported_problem(self):
        for problem in ({"p0": "1"}, {"p1": "1"}):
            reports = [record(**problem), record()]
            for comments in (reports, reports[::-1]):
                with self.subTest(problem=problem, first=comments[0]):
                    self.waits(outcome(CODE, comments), "open P0")

    def test_a_clean_review_does_not_cancel_a_doubt(self):
        doubt = record(kind="debate", risky="yes", reason="effect is unclear")
        for comments in ([doubt, record()], [record(), doubt]):
            self.waits(outcome(CODE, comments), "owner's approval")

    def test_one_debate_review_among_others_is_enough(self):
        for comments in ([DEBATE, record()], [record(), DEBATE]):
            self.ready(outcome(RISKY, comments, A), "Level 2")

    def test_a_newer_review_is_never_skipped_because_of_its_shape(self):
        newest = record(p1="1")
        for before in ("    ", "> ", "- ", "1. "):
            with self.subTest(before=before):
                shaped = "\n".join(before + line for line in newest.splitlines())
                self.assertFalse(outcome(CODE, [record(), shaped]).ready)
                self.assertFalse(outcome(CODE, [shaped, record()]).ready)

    def test_a_broken_record_waits_and_says_why(self):
        self.waits(outcome(CODE, [record(kind="quick")]), "Correct the comment: kind must be")

    def test_risky_code_needs_a_debate_review_and_the_owner(self):
        self.waits(outcome(RISKY, [], A), "No review record")
        self.waits(outcome(RISKY, [record()], A), "debate review")
        self.waits(outcome(RISKY, [DEBATE]), "owner's approval")
        self.ready(outcome(RISKY, [DEBATE], A), "Level 2")

    def test_a_project_can_choose_one_fresh_review_for_risky_code(self):
        doubt = record(risky="yes", reason="effect is unclear")
        for files, review in ((RISKY, record()), (CODE, doubt)):
            with self.subTest(files=files):
                self.waits(outcome(files, [], A, risky_review="fresh"), "No review record")
                self.waits(outcome(files, [review], risky_review="fresh"), "owner's approval")
                self.waits(outcome(files, [review], B, risky_review="fresh"), "owner's approval")
                self.ready(outcome(files, [review], A, risky_review="fresh"), "Level 2")
        for problem in ({"p0": "1"}, {"p1": "1"}):
            with self.subTest(problem=problem):
                self.waits(outcome(RISKY, [record(**problem)], A, risky_review="fresh"), "open P0")
        self.ready(outcome(RISKY, [DEBATE], A, risky_review="fresh"), "Level 2")

    def test_an_approval_covers_one_commit(self):
        self.waits(outcome(RISKY, [DEBATE], B), "owner's approval")

    def test_a_fallback_review_is_enough_with_a_reason(self):
        fallback = record(kind="fallback", reason="second model has no quota")
        self.ready(outcome(RISKY, [fallback], A), "Level 2")

    def test_the_reviewer_can_send_other_code_to_the_owner(self):
        doubt = {"risky": "yes", "reason": "effect is unclear"}
        self.waits(outcome(CODE, [record(**doubt)], A), "debate review")
        self.waits(outcome(CODE, [record(kind="debate", **doubt)]), "owner's approval")
        self.ready(outcome(CODE, [record(kind="debate", **doubt)], A), "Level 2")

    def test_a_reviewer_can_not_make_risky_code_safe(self):
        self.waits(outcome(RISKY, [record(kind="debate", risky="no")]), "owner's approval")

    def test_moving_a_file_out_of_a_risky_folder_is_risky(self):
        moved = outcome(("src/001.sql",), [record()], old_names=RISKY)
        self.waits(moved, "debate review")

    def test_the_file_limit_skips_generated_files(self):
        three = tuple(f"src/{n}.txt" for n in range(3))
        icons = tuple(f"icons/{n}.png" for n in range(9))
        self.ready(outcome(three + icons, [record()]), "Level 3")
        self.waits(outcome((*three, "src/3.txt"), [record()]), "4 files changed")

    def test_level_1_needs_only_the_owner(self):
        for files in (CODE, RISKY, DOCS):
            with self.subTest(files=files):
                self.waits(outcome(files, [DEBATE], default_level=1), "Level 1")
                self.waits(outcome(files, [], B, default_level=1), "Level 1")
                self.ready(outcome(files, [], A, default_level=1), "Level 1")


if __name__ == "__main__":
    unittest.main()
