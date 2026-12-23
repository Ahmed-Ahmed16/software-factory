"""The factory must not depend on one project or stack."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
STACK_WORDS = (
    "werdy rust cargo python pytest node npm typescript javascript java php laravel "
    "django react vue rails ruby golang kotlin swift postgres mysql mariadb sqlite "
    "mongodb supabase firebase docker vercel playwright"
).split()
NAMES_A_STACK = re.compile(rf"\b({'|'.join(STACK_WORDS)})\b", re.IGNORECASE)


def shared_text():
    """What a project copies or reads. The gate's own code is not part of it."""
    return [*ROOT.glob("*.md"), *ROOT.glob("templates/*")]


class AnyStack(unittest.TestCase):
    def test_shared_files_name_no_stack(self):
        files = shared_text()
        self.assertGreater(len(files), 5)
        for file in files:
            with self.subTest(file=file.name):
                self.assertEqual(NAMES_A_STACK.findall(file.read_text(encoding="utf-8")), [])

    def test_the_check_finds_a_stack_name(self):
        self.assertEqual(NAMES_A_STACK.findall("Run Cargo first"), ["Cargo"])


if __name__ == "__main__":
    unittest.main()
