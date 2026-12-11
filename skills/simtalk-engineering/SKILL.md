---
name: simtalk-engineering
description: Write, review, and refactor SimTalk for Siemens Plant Simulation models with maintainable structure. Use when producing paste-ready SimTalk, reviewing existing model code, shortening long waituntil or if conditions, handling randomness, routing, reservations, or statistics code, or running a code health check on a saved .psfm snapshot. Covers language limits that cause wrong code and the structural rules that keep model logic from turning into spaghetti.
---

# SimTalk Engineering

Use with `model-change-management`: that skill decides what to change; this one decides how the code should look.

## Language Facts That Commonly Break Agent Code

- **Do not invent functions, attributes, or methods.** Check the project's Plant Simulation version and existing code; if unsure whether something exists in that version, say so and give a fallback.
- **`waituntil` can only watch observable attributes, user-defined attributes, and global variables.** It cannot watch the return value of a user method, so a condition cannot be shortened by wrapping it in a method inside `waituntil`. `if` can call methods. To shorten a `waituntil`, use a monitor process that maintains a boolean attribute (see `references/patterns.md`).
- Keep array literals (`object[] := [a, b, c]`), parameter lists, and single expressions on one physical line; break code only at block boundaries. Indent `if`, `switch`, `for`, `while` blocks normally.
- `waituntil` without a defined release event can hang forever. For every wait, name the event that releases it.
- **SimTalk names are case-insensitive.** `Row` and `row` are the same variable; using both for different purposes silently overwrites one with the other. Use distinct names.
- A statement `a = b` is executed as an assignment, but it reads like a comparison. Always write `:=` for assignment.
- Refer to table columns by name (`t["Depth", i]`, `t.sort("Depth", "down")`), not by number. Column numbers break silently when a method is reused with a table of a different layout.
- Several methods resumed at the same time point run in an order that the model does not guarantee unless priorities (`prio`) say so. Logic that depends on that order is fragile.

## Structural Rules

1. **Decide and act separately.** A method that chooses a target should not change state, book resources, or draw random numbers as a side effect of being asked. If code calls a chooser just to "preview", that call must not alter the simulation.
2. **No new hard-coded instance names in class methods.** A class method that does `switch Name` with `root.Area._object` paths for every instance does not scale. For new behavior, prefer instance attributes (target list, ratio, mode) or a routing table. When existing code already does this, follow `model-change-management`: at the third special case, propose moving that decision to a table or attribute.
3. **Write a condition once.** When the same condition fragment appears more than twice, extract it: a helper method for `if`, a monitor flag for `waituntil`. Keep the original extra checks (pause, state, maintenance) when replacing, so results do not change.
4. **One randomness helper.** Draw random numbers only through one helper, only in the branch that needs the draw, and preferably on a dedicated stream per decision point so adding a draw elsewhere does not shift every other split. Mixing styles (`Random` variables, inline `z_uniform`, helpers) makes runs non-comparable.
5. **No magic numbers.** Ratios, capacities, weights, and thresholds live in a parameter table or attribute with a name and a comment. If the meaning of an existing number is unknown, ask and record it as debt.
6. **Statistics observe; control decides.** Statistics methods must not gate material flow, and control logic must not be written inside entrance or exit methods whose purpose is logging. Use a stats hook call from control code.
7. **Reservations read live state.** For mutual exclusion (booking a transfer car, a slot, a vehicle), read and set the live attribute in the same step. Do not replace it with a cached flag; two MUs at the same time point could both see "free".
8. **Branch-local variables.** Declare variables in the branch that uses them; never rely on a variable declared in another `case`.
9. **Derive, do not duplicate classes.** A copied class with identical methods must be changed twice for every fix. Prefer a derived class or shared helper methods.
10. **No leftovers.** Debug `print` goes behind a debug flag. Remove cases for objects that do not exist in the model, other projects' names, and commented-out blocks without an explanation.
11. **Comment the why.** One line at the top of each method: what it decides and who calls it. Comment non-obvious waits and priorities.

## Shortening Long Conditions

| Location | Technique | Result change |
|---|---|---|
| `if` / `elseif` | Helper method returning boolean | No (Class A) when extra checks are copied exactly |
| `waituntil` | Monitor process + boolean attribute | Possibly (Class B): flag updates one event later |
| Same condition in upstream release and in chooser | Merge into one decision point, or remove the second wait only when layout proves no other feeder | Class B, needs layout confirmation |

Monitor-flag rules: use the flag only in `waituntil`; use the live helper in `if`; every object whose flag is used must have its monitor started (otherwise the flag stays false and MUs hang); do not turn reservations into flags.

## Delivering Code

- Give object path, method, anchor (`case` label or unique text), and complete replacement code for the region.
- State change class A or B (definitions in `model-change-management`).
- If a new helper is introduced, say where it lives and how callers reach it.
- Note what was not compiled or run.

## Code Health Check

`scripts/simtalk_health.py` scans a saved `.psfm` directory (read-only) and prints a Markdown report:

```bash
python -I scripts/simtalk_health.py <snapshot.psfm> --out health.md
```

It reports the longest methods, long conditions, repeated condition fragments (object names normalised to `X`), `print`/`debug` statements, assignments written with `=` instead of `:=`, commented-out code, hard-coded `root.` paths, random-number calls per method, and `case` labels that match no object name in the snapshot. Run it at project handoff and after cleanup steps; compare the summary numbers over time. Treat the findings as review prompts, not automatic errors.

Built-in library folders (`BasicObjects`, `Tools`, `TestModel`, any `internal` folder) are skipped by default; pass `--all` to include them. Line numbers count from the first line of the method body, as in the method editor.

On a slow drive, copy only the files that contain `Program:` to a scratch folder, save a list of `Models/` object paths, and pass it with `--names-from <list.txt>` so the case-label check still sees every object name.

## References

- `references/patterns.md`: paste-ready helper patterns (live-check helper, monitor flag, random helper, least-loaded lane, table-driven targets, debug switch). Read it before writing any of these mechanisms.
