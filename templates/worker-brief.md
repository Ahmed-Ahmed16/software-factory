# Worker brief

## 1. Goal

* Issue: ___
* What a person sees or can do afterwards: ___
* What must stay the same: ___
* Not part of this change: ___

## 2. Files

* Work only in: ___ (branch ___, started from ___)
* May change: ___
* Must not change: ___
* Expected level: ___

## 3. What must pass

* A test for each changed behaviour. It fails before the change and passes after it.
* The project's check command from `factory.toml`.
* No file outside the list above has changed, and everything is committed.

## 4. When to stop and hand back

Do not find a way around these. Stop and say where things stand.

* The goal needs a file you must not change, or more scope.
* Two attempts to fix the same cause have failed.
* The brief contradicts the code, or a choice belongs to the owner.

## 5. What to send back

* The commit, and the list of changed files.
* The test output before and after the change.
* The result of the check command.
* What you did not test, and why.
* What slowed you down, and problems you saw outside this change. Report them, do not fix them.
