import re
import unittest
from pathlib import Path

from gate.review import Review, ReviewError, parse, reviews_of, write

A = "a" * 40
B = "b" * 40


def record(**changes):
    lines = {
        "factory-review": "1",
        "commit": A,
        "kind": "fresh",
        "p0": "0",
        "p1": "0",
        "risky": "no",
        "reason": "none",
    }
    lines.update(changes)
    return "\n".join(f"{key}: {value}" for key, value in lines.items() if value is not None)


class Parse(unittest.TestCase):
    def test_a_full_record(self):
        text = record(kind="debate", p0="1", p1="2", risky="yes", reason="effect: unclear")
        self.assertEqual(parse(text), Review(A, "debate", 1, 2, True, "effect: unclear"))

    def test_text_around_the_record_and_windows_line_ends(self):
        comment = f"Findings below.\n\n```text\n{record()}\n```\n\ncommit: not part of it\n"
        for text in (comment, comment.replace("\n", "\r\n")):
            self.assertEqual(parse(text), Review(A, "fresh", 0, 0, False, "none"))

    def test_other_comments_are_not_records(self):
        for text in ["", "Looks good", "The factory needs a review", "commit: abc"]:
            with self.subTest(text=text):
                self.assertIsNone(parse(text))

    def test_an_indented_record_is_read(self):
        for indent in ("    ", "\t", " "):
            with self.subTest(indent=indent):
                text = "\n".join(indent + line for line in record(p1="1").splitlines())
                self.assertEqual(parse(text), Review(A, "fresh", 0, 1, False, "none"))

    def test_a_record_in_any_other_shape_is_refused_not_skipped(self):
        shapes = [
            "> {}", "- {}", "1. {}", "12) {}", "a. {}", "# {}", "- [ ] {}", "**{}**", "`{}`",
            "| {} |", "<!-- {} -->", "<b>{}</b>", "Record: {}", "\u200b{}",
        ]
        for shape in shapes:
            with self.subTest(shape=shape):
                text = "\n".join(shape.format(line) for line in record(p1="1").splitlines())
                with self.assertRaisesRegex(ReviewError, "plain lines"):
                    parse(text)
        for first in [
            "Factory-Review: 1", "factory-review : 1", "**factory-review**: 1",
            "factory-review 1", "factory\u2011review: 1", "**factory**-review: 1",
            "factory_review: 1", "factory review: 1", "factoryreview: 1", "FactoryReview: 1",
            "factory\uff0dreview: 1", "factory\u00adreview: 1", "factory -- review: 1",
        ]:
            with self.subTest(first=first):
                with self.assertRaisesRegex(ReviewError, "plain lines"):
                    parse(record().replace("factory-review: 1", first))

    def test_a_second_mention_is_refused_in_any_shape(self):
        for second in (record(p1="3"), "1. " + record(p1="3"), "See the factory-review format"):
            with self.subTest(second=second):
                with self.assertRaisesRegex(ReviewError, "once"):
                    parse(record() + "\n\n" + second)

    def test_the_template_has_the_right_lines_and_must_be_filled_in(self):
        template = Path(__file__).parent.parent / "templates/review-record.md"
        block = re.search(r"```text\n(.*?)```", template.read_text(encoding="utf-8"), re.DOTALL)[1]
        with self.assertRaises(ReviewError):
            parse(block)
        filled = block
        for value in [A, "debate", "0", "0", "no", "none"]:
            filled = filled.replace("___", value, 1)
        self.assertEqual(parse(filled), Review(A, "debate", 0, 0, False, "none"))

    def test_mistakes_are_named(self):
        cases = [
            ({"factory-review": "2"}, "factory-review"),
            ({"commit": "aaaaaaa"}, "commit"),
            ({"commit": "A" * 40}, "commit"),
            ({"kind": "quick"}, "kind"),
            ({"p0": ""}, "p0"),
            ({"p0": "-1"}, "p0"),
            ({"p1": "none"}, "p1"),
            ({"p1": None}, "p1"),
            ({"risky": "maybe"}, "risky"),
            ({"risky": "yes"}, "reason"),
            ({"kind": "fallback"}, "reason"),
            ({"kind": "fallback", "reason": ""}, "reason"),
        ]
        for changes, message in cases:
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ReviewError, message):
                    parse(record(**changes))

    def test_double_answers_are_refused(self):
        with self.assertRaisesRegex(ReviewError, "p1 appears twice"):
            parse(record() + "\np1: 3")


class Write(unittest.TestCase):
    def test_what_is_written_can_be_read_back(self):
        for review in [
            Review(A, "fresh", 0, 0, False, "none"),
            Review(B, "debate", 1, 12, True, "effect: unclear"),
            Review(A, "fallback", 0, 0, False, "no quota"),
        ]:
            for findings in ("", "One question about `save`.\n\np1: not a real line"):
                with self.subTest(review=review, findings=findings):
                    text = write(review, findings)
                    self.assertEqual(parse(text), review)
                    self.assertIn(findings, text)

    def test_what_the_gate_would_refuse_is_not_written(self):
        good = {"commit": A, "kind": "fresh", "p0": 0, "p1": 0, "risky": False, "reason": "none"}
        cases = [
            ({"commit": "aaaaaaa"}, "", "commit"),
            ({"kind": "quick"}, "", "kind"),
            ({"p1": -1}, "", "p1"),
            ({"risky": True}, "", "reason"),
            ({"kind": "fallback"}, "", "reason"),
            ({"reason": "one\np1: 0"}, "", "p1 appears twice"),
            ({"reason": "one\ntwo"}, "", "one line"),
            ({}, "The factory review is done", "once"),
        ]
        for changes, findings, message in cases:
            with self.subTest(changes=changes, findings=findings):
                with self.assertRaisesRegex(ReviewError, message):
                    write(Review(**{**good, **changes}), findings)


class ReviewsOf(unittest.TestCase):
    def test_every_record_for_the_commit_counts(self):
        comments = [record(p1="1"), "thanks", record(), record(commit=B, p1="5")]
        self.assertEqual(sorted(review.p1 for review in reviews_of(A, comments)), [0, 1])

    def test_a_record_for_another_commit_does_not_count(self):
        self.assertEqual(reviews_of(A, [record(commit=B)]), [])
        self.assertEqual(reviews_of(A, []), [])

    def test_a_broken_record_blocks_until_a_readable_one_follows(self):
        broken = record(kind="quick")
        self.assertEqual(len(reviews_of(A, [broken, record()])), 1)
        for comments in ([record(), broken], [broken], [broken, record(commit=B)]):
            with self.subTest(comments=len(comments)):
                with self.assertRaises(ReviewError):
                    reviews_of(A, comments)

    def test_a_broken_record_does_not_hide_older_ones(self):
        comments = [record(p1="1"), record(kind="quick"), record()]
        self.assertEqual(sorted(review.p1 for review in reviews_of(A, comments)), [0, 1])


if __name__ == "__main__":
    unittest.main()
