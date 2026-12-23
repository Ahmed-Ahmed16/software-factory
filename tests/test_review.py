import re
import unittest
from pathlib import Path

from gate.review import Review, ReviewError, parse, review_of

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


class ReviewOf(unittest.TestCase):
    def test_the_newest_record_for_the_commit_counts(self):
        comments = [record(p1="1"), "thanks", record(p1="0"), record(commit=B, p1="5")]
        self.assertEqual(review_of(A, comments).p1, 0)
        self.assertEqual(review_of(A, comments[:2]).p1, 1)

    def test_a_record_for_another_commit_does_not_count(self):
        self.assertIsNone(review_of(A, [record(commit=B)]))
        self.assertIsNone(review_of(A, []))

    def test_only_a_newer_broken_record_blocks(self):
        broken = record(kind="quick")
        self.assertIsNotNone(review_of(A, [broken, record()]))
        with self.assertRaises(ReviewError):
            review_of(A, [record(), broken])


if __name__ == "__main__":
    unittest.main()
