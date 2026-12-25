# Levels

The level says how much proof a change needs and whether the owner must approve it. It follows from how bad a mistake is and whether it can be undone, never from the size of the change. One changed line can lose data.

When a change touches several areas, the strictest level wins.

| Level | Used for | Before the merge | The owner |
| --- | --- | --- | --- |
| **1. Read the code** | A project with no risk list yet, or any change the owner wants to read | CI | Reads the change and approves it |
| **2. Approve the evidence** | Risky paths | CI and a debate review, or one fresh review if the project chooses it | Reads a [one page summary](templates/owner-summary.md) and approves |
| **3. Agents merge** | All other code | CI and one fresh review | Checks one result after every 2 to 4 merges |
| **Docs** | Text files outside the risky paths | CI | Nothing |

* **Fresh review:** one reviewer in a new session who did not write the change.
* **Debate review:** two different models. One finds problems and the other tries to prove it wrong.

A project sets `risky_review = "fresh"` in `factory.toml` when it does not use a second model. One model can miss what another would catch, so the owner makes that choice. The owner's approval is needed either way.

## What counts as risky

Each project lists its own paths. These kinds of code usually belong there:

* the database, and who may read or change what;
* sign in, accounts and secrets;
* money;
* saved data, sync and import;
* numbers people rely on;
* CI, deploys, and the factory's own rules.

Paths do not show everything. The reviewer also marks a change as risky when its effect is unclear, when evidence is missing or contradicts itself, or when a test expectation changed and the owner did not ask for it.

## An approval covers one commit

The owner approves the version they saw. A new commit needs a new approval and a new review record.

## Moving between levels

**To level 2, at once.** A bug reaches `main` and does one of these:

* shows a wrong number;
* loses or changes someone's data;
* exposes something private;
* breaks a main screen or the live service.

The same applies when a change gets around a check. The area stays at level 2 until a new check fails on the old bug and passes on the fix.

**To level 3, only when all of these are true:**

1. The last 10 changes in the area merged with no serious bug that the automatic checks had missed.
2. An automatic check covers the area's most likely serious mistake.
3. Agents use their own account, so they can not approve in the owner's name.
4. The owner says yes.

The number 10 is a judgment. Change it when you have data.

**Never level 3:** database migrations, access rules, sign in and secrets, and the factory's own rules. Undoing the first three may not undo the harm. The last would let an agent loosen the rules that control it.

## The outer loop

After every 2 to 4 merges:

1. **Retro.** Collect what went wrong from worker notes, review findings and failed checks. Keep what happened twice or was high risk.
2. **Correct.** Fix each kind of mistake as high on this list as you can:
   1. Change the design so the mistake can not happen.
   2. Let types or lint catch it.
   3. Add a test.
   4. Write a rule. This is the last choice, because nothing fails when a rule is ignored.
3. **Prove.** Show that the new check fails on the old bug and passes on the fix.
