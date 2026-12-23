# Software factory

The path a change takes from idea to `main`: who builds it, which checks run, who reviews it, and when the owner must say yes. It works for any project and any stack.

The main idea: **a rule that matters gets a check that fails when the rule is skipped.**

**Status:** the levels and templates are ready to use by hand. The merge gate that enforces them is the next step and is not built yet.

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

## Rule for this repo

Nothing outside `examples/` may name a project, a language, a framework or a database.
