# Spec card: <decision point name>

Copy per decision point (`notes/specs/<object-or-topic>.md`). Fill every field or mark it `待确认` / `Review`. Write in business language first; code references go in the last section.

| Field | Content |
|---|---|
| Trigger | <object, event: entrance / sensor / exit / timer / order> |
| Candidates | <targets the MU / vehicle can go to> |
| Rule | <how one target is chosen; tie-break> |
| Blocked case | <if no target is available: where it waits, which resources it holds> |
| Parameters | <ratio / capacity / priority, table or attribute name, default value> |
| Variants | <product, color, carrier type, shift differences> |
| Statistics | <what is counted, where> |
| Interactions | <other decision points feeding the same targets or sharing resources> |
| Source | <document / page / user message that defines the rule> |
| Status | Draft / Confirmed by user on <date> / Implemented in snapshot <name> |

## Open items

- [ ] <question for the user>

## Implementation

- Method / location: <object path, case label>
- Helpers used: <...>
- Change log entries: <dates>
