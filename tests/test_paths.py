import unittest

from gate.paths import matches, matches_any


class Matches(unittest.TestCase):
    def test_patterns(self):
        cases = [
            ("README.md", "README.md", True),
            ("docs/README.md", "README.md", False),
            ("README.md", "**/*.md", True),
            ("docs/deep/plan.md", "**/*.md", True),
            ("docs/plan.md.sql", "**/*.md", False),
            ("db/changes/001.sql", "db/**", True),
            ("db/.hidden", "db/**", True),
            ("dbx/001.sql", "db/**", False),
            ("old/db/001.sql", "db/**", False),
            ("src/score.ts", "src/*.ts", True),
            ("src/deep/score.ts", "src/*.ts", False),
            ("src/deep/score.ts", "src/**/score.ts", True),
            ("src/score.ts", "src/**/score.ts", True),
            ("a1.txt", "a?.txt", True),
            ("a/.txt", "a?.txt", False),
            ("factoryxtoml", "factory.toml", False),
            ("DB/001.sql", "db/**", False),
            ("db/odd\nname.sql", "db/**", True),
        ]
        for path, pattern, expected in cases:
            with self.subTest(path=path, pattern=pattern):
                self.assertIs(matches(path, pattern), expected)

    def test_any_needs_one_match(self):
        self.assertTrue(matches_any("b.md", ["a.md", "b.md"]))
        self.assertFalse(matches_any("c.md", ["a.md", "b.md"]))
        self.assertFalse(matches_any("c.md", []))


if __name__ == "__main__":
    unittest.main()
