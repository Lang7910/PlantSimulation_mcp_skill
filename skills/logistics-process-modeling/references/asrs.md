# AS/RS and Automated Storage

Reference for modeling automated storage and retrieval systems: unit-load stacker cranes, miniload cranes, shuttle systems (one shuttle per level or shuttles changing levels via a lift), container lifts, and high-bay warehouses built with Plant Simulation library objects (for example HBW3D) or custom rack frames.

Use it during the data audit and when writing spec cards for storage decisions. Project facts (aisle counts, speeds, object paths) belong in the project `AGENTS.md`, not here.

## Decide the Abstraction First

| Study question | Usually enough | Needs detailed device model |
|---|---|---|
| Is storage capacity enough for the WIP / buffer target? | Store or buffer with capacity, inventory curve | No |
| Can the system reach the required in/out throughput? | Device cycle time per move (table or formula), task queue | Kinematics only if cycle times are unknown |
| Effect of storage strategy, relocations, deep lanes | Slot-level inventory table, assignment rules, relocation tasks | Yes |
| Interaction with feeding conveyors, sequencing, release groups | Slot-level model plus I/O point blocking | Yes |

Do not build crane kinematics and slot tables when the question is only capacity. State the chosen level in the spec card.

## Data to Collect

- **Geometry**: aisles, sides, levels, bays per level, lane depth per side (single, double, multi-deep), slot pitch, I/O point positions and heights.
- **Devices**: cranes per aisle, shuttles per level or shared shuttles plus a level-change lift, inbound and outbound lifts, transfer conveyors.
- **Kinematics**: speed, acceleration, deceleration per axis; loaded versus empty values; whether horizontal and vertical travel run simultaneously; fork or load-handling time; load/unload times; lift speed and transfer times.
- **Operating rules**: single versus dual command cycles, alternating in/out mode, priority of relocation tasks, release rules from upstream or downstream.
- **Storage assignment**: random, nearest free, class-based (ABC), same type per deep lane, balance across aisles or levels, reserved stock.
- **Retrieval selection**: FIFO by storage time, nearest, unblocked slots first, specific item versus any item of a type.
- **Relocation**: when it is allowed, where a blocking load goes, whether the blocker may stay in the same lane.
- **Initial inventory**: fill level and type distribution at start; whether a warm-up period replaces it.
- **Availability**: failures per device (MTTF/MTTR or availability), shift calendar, planned stops.
- **Statistics required**: in/out throughput per hour, cycle time distribution, device utilization by state, inventory level over time, relocation count, outlet blocking time.

Missing optional data is not fatal; mark it `Review` and state the assumption.

## Spec Card Questions per Decision Point

For each of these, write a spec card (`model-change-management`):

1. **Inbound slot assignment**: which slots are candidates, how one is chosen, what happens when none is free (wait, relocate, reject upstream).
2. **Outbound selection**: which load of the requested type, how ties are broken, what happens when the only candidates are blocked.
3. **Task sequencing per device**: FIFO, alternating in/out, relocation first, priorities by order.
4. **Relocation**: trigger, target slot rule, whether it is counted in throughput.
5. **I/O point blocking**: what the device does when the outlet is occupied or the inlet is empty, and **which event restarts it**.
6. **Shared devices**: lift or shuttle shared between levels or aisles; how requests are queued and how a shuttle is pulled to another level.

## Implementation Skeleton

Most custom AS/RS models share this structure. Reuse it instead of inventing a new one per project.

- **Task table** per device or aisle: task number, load, created time, task type (`In`, `Out`, `ChangeStore`/relocation, `DirectOut`), target store, slot coordinates, depth, status. Use a unique, monotonically increasing task number; never reuse one.
- **Inventory table** per store: slot ID, load, type, store object, bay coordinates, depth position, number of loads blocking it, slot state, storage time.
- **Slot states**: empty → `MoveIn` (reserved) → `Stored` → `MoveOut` (reserved) or `ChangeStore` (being relocated) → empty. Reserve at assignment time so two tasks cannot target one slot.
- **Pull-based dispatch**: creating a task starts execution if the device is idle; execution is move → load → move → unload; finishing a task records statistics, removes the task, and pulls the next executable task.
- **Late binding**: an `Out` task for "any load of type X" may pick its slot only when the device is about to execute it; record which rule applies.
- **Restart triggers**: if no task is executable (outlet occupied, store full), set the device state to blocked and restart it from the event that clears the cause (outlet exit control, task creation, slot release). A device with no restart path stops forever.
- **Deep lanes**: keep a blocked-by count per slot and recompute it after every store/retrieve; insert relocation tasks at the front of the queue.
- **Simultaneous axes**: when horizontal and vertical travel overlap, run them as two call chains and wait until both finished flags are set.
- **Loaded versus empty**: switch speed and acceleration on load and unload.

## Validation

- Compute a theoretical cycle time per move type from the kinematics (reference cycles such as FEM 9.851 are a common basis) and compare with the simulated mean cycle time. Large gaps mean either wrong parameters or extra waiting.
- Throughput check: `in + out per hour ≈ 3600 / mean cycle time` per device for a saturated device.
- Inventory sanity: no slot both empty and reserved at the end, no load in two slots, inventory curve not drifting unless intended.
- At the end of the run: list tasks still in the queue and how long they waited; a task that waited the whole run indicates a missing restart trigger.

## Pitfalls Seen in Real Models

- Selection methods copied between classes whose tables differ; a sort on a column number that does not exist in the other table. Refer to table columns by name.
- Two different rules for the same decision (random assignment at task creation, balanced assignment when the task is re-tried).
- A task appended with an un-incremented task number, so lookups by task number hit the wrong row.
- Depth logic that assumes at least two positions per lane and finds nothing in single-deep racks.
- All random decisions sharing one stream (`RandomNumbersVariant` used as the stream number), so any extra draw shifts every other decision.
- Utilization computed by adding a whole task's duration when it finishes; tasks crossing a reporting interval inflate that interval above 100%. Accumulate time at state changes instead.
- Empty stub methods and placeholder returns (an exit chooser that always returns the same conveyor) left in production code.
