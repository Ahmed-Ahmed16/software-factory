# Software factory

The path a change takes from idea to `main`: who builds it, which checks run, who reviews it, and when the owner must say yes. It works for any project and any stack.

The main idea: **a rule that matters gets a check that fails when the rule is skipped.**

**Status:** the levels, the templates and the merge gate are built. This repo uses its own gate.

## The path

1. **Scope.** Write a [worker brief](templates/worker-brief.md): the goal, the files that may change, and what must pass.
2. **Build.** A worker makes the change on its own branch, starting with a failing test.
3. **Check and review.** The project's own checks run. A reviewer who did not write the change follows the [reviewer brief](templates/reviewer-brief.md) and leaves a [review record](templates/review-record.md).
4. **Decide.** The [level](LEVELS.md) says whether the owner approves first or an agent may merge.
5. **Learn.** After every 2 to 4 merges, turn repeated mistakes into checks. See [the outer loop](LEVELS.md#the-outer-loop).

## What the factory knows about a project

Three things, all from one settings file, `factory.toml`:

* the command that runs the project's checks;
* the CI checks that must be green;
* the paths where a mistake is hard to undo.

It does not know the language, the framework or the database. A new stack needs new settings, not new factory code.

## Add it to a project

1. Copy [templates/factory.toml](templates/factory.toml) to the root of the project.
2. Fill in the check command and the CI check names.
3. List the risky paths. Ask of each folder: if this goes wrong, can we undo it, and who gets hurt? The two files in [examples/](examples) show finished lists for different stacks.
4. Until the list is written, leave `default_level = 1`. The owner then reads every change.
5. When the list is written, set `default_level = 3`. Risky paths still need the owner.
6. Link to [LEVELS.md](LEVELS.md) from the file your agents read first, such as `AGENTS.md`.
7. Copy [templates/factory-gate.yml](templates/factory-gate.yml) to `.github/workflows/`, and fill in the commit of this repo to use.
8. Create a label named `owner-approved`.
9. Watch the gate on a few pull requests. Until the next step it only reports, and blocks nothing.
10. Protect the main branch: changes only through pull requests, and both the CI checks and `factory/gate` must be green.

After you make `factory.toml` stricter in any way, such as a new risky path, fewer docs paths or a lower file cap, comment on each open pull request. The gate reads the rules when something happens on a pull request, so one that is already green stays green until then.

## How the gate works

It sets one status on each pull request, `factory/gate`, and its text says what is missing.

* It reads `factory.toml` from the main branch, so a pull request can not loosen its own rules.
* It never downloads or runs the pull request's code.
* It counts only reviews posted by the account that owns the repo. If somebody else edits one, the gate stops.
* The owner approves by adding the `owner-approved` label. The gate notes the commit in a comment. A new commit removes the label.
* If anything goes wrong while it checks, the status is an error and the merge stays blocked.

**Limits:** it works for repos owned by a person, not by an organization. It catches skipped steps, not faked ones: an agent that uses the owner's account can also post a review or add the label. Somebody with write access can delete a review comment, so give write access only to people you trust.

## Rule for this repo

Nothing outside `examples/` may name a project, a language, a framework or a database.
