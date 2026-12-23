# Reviewer brief

You did not write this change. Look for ways it is wrong.

## 1. What to review

* Pull request: ___
* Commit: ___ (stop if the branch has moved on)
* What it should do: ___
* What must stay the same: ___

Read the change and the goal, not the author's reasoning. If you take on their view, you take on their blind spots.

## 2. Limits

Change nothing in the project. Put any test script outside it.

## 3. What to look for

* Wrong results, lost data, and access given to the wrong person.
* Everything that uses the changed code, not only the changed lines.
* Empty, very large, repeated, late and out of order input.
* Tests that would still pass if the change were broken.
* Changed test expectations. A new expectation is a new rule: did the owner ask for it?

## 4. How to report a problem

Give the file and line, the exact steps or input, what goes wrong, and the smallest fix. If you can not say how it fails, call it a question.

| Severity | Meaning | Blocks the merge |
| --- | --- | --- |
| P0 | Loses data, exposes something private, or breaks the live service | Yes |
| P1 | Gives a wrong result or breaks a feature | Yes |
| P2 | Worth fixing, but nobody is harmed if it waits | No |

## 5. What to leave behind

Post a [review record](review-record.md) on the pull request with `gate/record.py`. Say what you ran and what you only read.
