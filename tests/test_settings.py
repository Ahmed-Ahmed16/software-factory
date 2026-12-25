import unittest
from pathlib import Path

from gate.settings import SettingsError, load

ROOT = Path(__file__).parent.parent
GOOD = """
version = 1
default_level = 3
[checks]
local = "run checks"
ci = ["check"]
[files]
max = 35
generated = ["icons/**"]
docs = ["**/*.md"]
[[risk]]
name = "Data"
why = "Hard to undo"
paths = ["db/**"]
[[risk]]
name = "Rules"
why = "They control the rest"
paths = ["factory.toml", "AGENTS.md"]
"""


class Load(unittest.TestCase):
    def test_good_settings(self):
        settings = load(GOOD)
        self.assertEqual(settings.default_level, 3)
        self.assertEqual(settings.local_check, "run checks")
        self.assertEqual(settings.ci_checks, ("check",))
        self.assertEqual(settings.max_files, 35)
        self.assertEqual(settings.generated, ("icons/**",))
        self.assertEqual(settings.docs, ("**/*.md",))
        self.assertEqual(settings.risky, ("db/**", "factory.toml", "AGENTS.md"))

    def test_risky_code_needs_a_debate_unless_the_project_says_otherwise(self):
        self.assertEqual(load(GOOD).risky_review, "debate")
        for kind in ("debate", "fresh"):
            with self.subTest(kind=kind):
                chosen = GOOD.replace("[checks]", f'risky_review = "{kind}"\n[checks]', 1)
                self.assertEqual(load(chosen).risky_review, kind)

    def test_every_example_loads(self):
        examples = sorted((ROOT / "examples").glob("*.toml"))
        self.assertGreaterEqual(len(examples), 2)
        for example in examples:
            with self.subTest(example=example.name):
                load(example.read_text(encoding="utf-8"))

    def test_the_template_must_be_filled_in_first(self):
        template = (ROOT / "templates/factory.toml").read_text(encoding="utf-8")
        with self.assertRaisesRegex(SettingsError, "___"):
            load(template)
        load(template.replace('"___"', '"filled in"'))

    def test_mistakes_are_named(self):
        cases = [
            ("version = 1", "version = 2", "version"),
            ("version = 1", "version = true", "version"),
            ("default_level = 3", "default_level = 2", "default_level"),
            ("default_level = 3", "", "default_level"),
            ("max = 35", "max = 0", "max"),
            ("max = 35", 'max = "35"', "max"),
            ("max = 35", "max = true", "max"),
            ('ci = ["check"]', "ci = []", "checks.ci"),
            ('ci = ["check"]', 'ci = "check"', "checks.ci"),
            ('local = "run checks"', 'local = " "', "checks.local"),
            ('paths = ["db/**"]', "paths = []", "risk block 1"),
            ('paths = ["db/**"]', "paths = [1]", "risk block 1"),
            ('paths = ["db/**"]', 'path = ["db/**"]', "risk block 1"),
            ("[checks]", 'surprise = "x"\n[checks]', "surprise"),
            ("[checks]", 'risky_review = "none"\n[checks]', "risky_review"),
            ("[checks]", 'risky_review = "fallback"\n[checks]', "risky_review"),
            ("[checks]", 'risky_review = ["fresh"]\n[checks]', "risky_review"),
            ('name = "Data"', 'name = "Data"\nrisky_review = "fresh"', "risky_review"),
            ("[checks]", "[checks", "TOML"),
            ('why = "Hard to undo"', 'why = "Because ___"', "___"),
            ('ci = ["check"]', 'ci = ["check", "___"]', "___"),
        ]
        for old, new, message in cases:
            with self.subTest(new=new):
                self.assertIn(old, GOOD)
                with self.assertRaisesRegex(SettingsError, message):
                    load(GOOD.replace(old, new, 1))

    def test_a_risk_list_is_required(self):
        with self.assertRaisesRegex(SettingsError, "risk"):
            load(GOOD.split("[[risk]]")[0])


if __name__ == "__main__":
    unittest.main()
