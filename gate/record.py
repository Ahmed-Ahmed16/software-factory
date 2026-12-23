"""Write a review record, so nobody has to type one by hand.

Run it from this repo's folder:

    python -m gate.record --commit <full id> --kind fresh --p0 0 --p1 0

It prints the comment. Add --post with the pull request's link to post it too.
"""

import argparse
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from gate.review import KINDS, Review, ReviewError, write


def post_comment(link: str, text: str) -> None:
    """Post the text on the pull request, using the GitHub command line tool."""
    subprocess.run(
        ["gh", "pr", "comment", link, "--body-file", "-"],
        input=text.encode("utf-8"),
        check=True,
    )


def main(
    arguments: Sequence[str] | None = None,
    post: Callable[[str, str], None] = post_comment,
) -> int:
    parser = argparse.ArgumentParser(prog="gate.record", description="Write a review record.")
    parser.add_argument("--commit", required=True, help="full id of the reviewed commit")
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--p0", required=True, type=int, help="open P0 problems")
    parser.add_argument("--p1", required=True, type=int, help="open P1 problems")
    parser.add_argument("--risky", action="store_true", help="the owner should decide")
    parser.add_argument("--reason", default="none", help="needed for risky and fallback")
    parser.add_argument("--findings", help="a text file to put under the record")
    parser.add_argument("--post", metavar="LINK", help="post it on this pull request")
    chosen = parser.parse_args(arguments)

    review = Review(chosen.commit, chosen.kind, chosen.p0, chosen.p1, chosen.risky, chosen.reason)
    try:
        findings = Path(chosen.findings).read_text(encoding="utf-8") if chosen.findings else ""
        text = write(review, findings)
        if chosen.post:
            post(chosen.post, text)
    except (ReviewError, OSError, UnicodeDecodeError, subprocess.CalledProcessError) as error:
        print(f"No record written: {error}", file=sys.stderr)
        return 1
    print(text, end="")
    return 0


if __name__ == "__main__":
    # Findings can be in any language, whatever the terminal's own encoding is.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
