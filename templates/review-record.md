# Review record

Post this as a comment on the pull request, with your findings under it. It is proof that a review happened, and of which commit.

Let `gate/record.py` write it. It fills in the lines below, refuses what the gate could not read, and can post the comment. Its first lines show how to run it.

```text
factory-review: 1
commit: ___
kind: ___
p0: ___
p1: ___
risky: ___
reason: ___
```

| Line | What to write |
| --- | --- |
| `factory-review` | The version of this format. Leave it at 1 |
| `commit` | The full id of the commit you reviewed |
| `kind` | `fresh` for one reviewer, `debate` for two models, `fallback` when a debate review was needed but could not run |
| `p0`, `p1` | How many are still open. Both must be 0 to merge |
| `risky` | `yes` if the owner should decide, whatever the paths say. Otherwise `no` |
| `reason` | Needed when `risky` is `yes` or `kind` is `fallback`. Otherwise `none` |

If you write it by hand, use plain lines. Put the words "factory" and "review" side by side nowhere else in the comment, in any spelling. If the gate can not read a record, it waits until that comment is corrected. A new record does not replace it.

Every record for the newest commit counts. A clean one does not cancel a P0, a P1 or a doubt that another one reports. To clear those, fix the problem in a new commit. If the report was wrong, correct that comment itself, so the change shows in its history.

After a new commit, older records no longer count. Review again and post a new one.
