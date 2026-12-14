---
name: model-change-management
description: Plan, scope, classify, record, and hand over changes to a simulation model so the code does not degrade into patch-on-patch spaghetti. Use before writing any new routing, dispatch, buffer, release, failure, or statistics logic; when a request is short or under-specified; when fixing a bug in model logic; when the same area has been patched several times; and at the end of a session that changed model logic. Also use for reports and slide decks built from simulation results.
---

# Model Change Management

Agents follow instructions literally. Users describe changes briefly and leave out cases they have not thought of yet. Together this produces code that is patched again every time a missing case appears, until nobody can read it. This skill puts a short design step before code and keeps a record afterwards.

## Size the Request First

- **Small** (a parameter value, a typo, one condition in an existing branch, a question): just do it; record it in the change log if it touched the model.
- **Behavior change** (new route, new rule, new resource, new loop, a fix whose cause is not obvious): write or update a spec card first, then code.
- **Structural** (the same decision is implemented in several places, a third special case, a copied class): propose a refactor plan before adding anything.

## Spec Card Before Code

For every decision point (a transfer car choosing an exit, a diverter, a release rule, a dispatcher, a storage-location rule), write one spec card in `notes/specs/`. The template is in `templates/project/notes/specs/spec-card.md`.

Fields that must be filled or marked as open:

- Trigger: which object and which event (entrance, sensor, exit, timer, order).
- Candidates: where the MU or vehicle can go.
- Rule: how one candidate is chosen, including ties.
- Blocked case: if no candidate is available, where it waits and which resources it holds while waiting.
- Parameters: ratios, capacities, priorities, and where each value lives (table or attribute name, default).
- Variants: product, color, carrier type, or shift differences.
- Statistics: what is counted and where.
- Interactions: other decision points that feed the same targets or share the same resource.
- Open items, marked `Review` / `Review`.

Use the card to ask the user. Ask about the empty fields, in business language. Do not fill a gap with a guess and hide it in code. When the user cannot answer yet, implement the stated assumption, put it in the card, and log it as debt.

## Three Questions Before Writing Code

1. Which existing mechanism does this belong to? Extend it instead of starting a parallel one.
2. Which existing helper or table can be reused? Do not paste another copy of an existing condition or loop.
3. How many special cases does this location already have? At the third special case for the same decision, stop and propose a structural change (table-driven rule, helper method, separate method per mechanism) instead of adding another `case`.

## Change Classes

Classify every delivered change:

- **Class A — no result change.** Remove dead code, remove an ineffective duplicate wait, replace a repeated condition in `if` with a helper call, extract identical logic into a method, rename locally. Verification: compile and a short run without errors.
- **Class B — may change results.** Anything that alters event order at the same time point, consumes random numbers differently, changes a parameter, changes a blocking or reservation rule, or changes routing. Verification: run with the same random-number variant as a baseline and compare throughput, key line statistics, and carrier or stock statistics. Explain the differences before calling it done.

Rules:

- One delivery changes one mechanism. Do not bundle a refactor with a behavior change.
- Do Class A cleanups before Class B changes in the same area, so the B diff is readable.
- Never describe a Class B change as "no effect" without a baseline comparison.
- For paired Class B runs on saved copies, use `plantsim-com`. Match the initial conditions, variant, warm-up and measurement window. Verify the final clock and exclude incomplete runs from the comparison. Use `agentsocket-modeling` when the task requires an authorized run in the open model.

## Delivering a Change

Check the project access policy before connecting. If live work is permitted, follow `simtalk-engineering` for Method changes. Read `methodinfo` on the correct instance or class, record the UUID, revision and inheritance, and check the proposed source with `methodcheck` where available. A valid check provides syntax evidence only. For an authorized `methodset` use the same verified revision. Reread the stored source and any affected control bindings. If access or support is missing, state the verification gap and use the manual workflow.

Keep separate evidence for candidate validation, stored source and behavior. A Class A short run or a Class B baseline comparison remains pending until actually observed. For saved-copy experiments, confirm which revision was included. An unsaved live change will not appear in an older disk copy.

For authorized AgentSocket changes, report the live model identity, affected objects, previous and verified values or revisions, change class and verification evidence. Use `agentsocket-modeling` for preflight, control binding, readback and recovery. State whether verification includes a run. The user controls saving.

When delivering a manual edit, include the following items.

1. Object path and exact location (method, `case` label, anchor text; line numbers only as a hint, they drift between snapshots).
2. Complete paste-ready code for the replaced region.
3. Change class and what to verify.
4. Which spec card or log entry it belongs to.

When the user supplies a fresh saved snapshot, compare it with the intended change. Keep unsaved live observations separate.

## Change Log and Debt Ledger

Keep `notes/changelog.md` (template in `templates/project/notes/changelog.md`):

- Change entries: date, snapshot, location, what and why, class, verification level reached.
- Debt entries: shortcuts taken on purpose (hard-coded value, duplicated condition, missing case, unverified assumption), with location and the condition for paying it back.

When open debt in one area exceeds about five items, or the same area gets a third patch, propose paying the debt down before adding new features there. The user decides; the agent raises it.

## Bug Fixes

- Locate the cause in current live evidence or a dated snapshot before proposing code. Explain the mechanism behind the symptom.
- Fix the cause in the mechanism that owns it. A guard added downstream of the real cause is debt and must be logged as such.
- Check whether the same defect pattern exists elsewhere (copied branches, copied classes) and list those locations.

## Handoff

At the end of a session that changed or planned model logic, update `notes/handoff.md` (template in `templates/project/notes/handoff.md`): current snapshot, what was delivered, what the user still has to paste or verify, next step, open risks. The next session starts from that file, not from chat history.

## Reports and Slide Decks

The same failure appears in documents: polished formatting around weak content. Before formatting:

1. Write the audience, the decision the document supports, and the three to five conclusions.
2. Build the storyline: one message per page or section, each backed by a number, chart, or model evidence.
3. Only then lay out pages. Remove pages that carry no message.
