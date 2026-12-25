import unittest

from gate.level import Level, level_for
from gate.settings import Settings


def settings(default_level=3):
    return Settings(
        default_level=default_level,
        risky_review="debate",
        local_check="run checks",
        ci_checks=("check",),
        max_files=35,
        generated=(),
        docs=("**/*.md",),
        risky=("db/**", "AGENTS.md"),
    )


class LevelFor(unittest.TestCase):
    def test_other_code_is_merged_by_agents(self):
        self.assertEqual(level_for(["src/page.txt"], settings()), Level.AGENTS_MERGE)

    def test_a_risky_file_needs_approval(self):
        self.assertEqual(level_for(["db/001.sql"], settings()), Level.APPROVE)

    def test_text_alone_is_docs(self):
        self.assertEqual(level_for(["README.md", "docs/plan.md"], settings()), Level.DOCS)

    def test_a_risky_path_beats_docs(self):
        self.assertEqual(level_for(["AGENTS.md"], settings()), Level.APPROVE)

    def test_the_strictest_file_wins_in_any_order(self):
        files = ["README.md", "src/page.txt", "db/001.sql"]
        self.assertEqual(level_for(files, settings()), Level.APPROVE)
        self.assertEqual(level_for(files[::-1], settings()), Level.APPROVE)

    def test_docs_do_not_loosen_code(self):
        files = ["README.md", "src/page.txt"]
        self.assertEqual(level_for(files, settings()), Level.AGENTS_MERGE)
        self.assertEqual(level_for(files[::-1], settings()), Level.AGENTS_MERGE)

    def test_the_owner_reads_everything_at_default_level_1(self):
        for path in ["src/page.txt", "db/001.sql", "README.md"]:
            with self.subTest(path=path):
                self.assertEqual(level_for([path], settings(default_level=1)), Level.READ_CODE)

    def test_no_files_is_an_error(self):
        for default_level in (1, 3):
            with self.subTest(default_level=default_level):
                with self.assertRaises(ValueError):
                    level_for([], settings(default_level))


if __name__ == "__main__":
    unittest.main()
