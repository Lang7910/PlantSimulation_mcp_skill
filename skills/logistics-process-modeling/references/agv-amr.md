# AGV / AMR and Line Feeding

Reference for modeling automated guided vehicles and autonomous mobile robots: freely moving vehicles on a path network (for example the Plant Simulation library "Line Feeding by Freely Moving AGV"), track-bound transporters, and tugger or milk-run trains. Typical uses: line-side material supply, empty-container return, transfers between lines or buffers.

Use it during the data audit and when writing spec cards for transport decisions. Project facts (fleet size, object paths, task tables) belong in the project `AGENTS.md`.

## Decide the Abstraction First

| Study question | Usually enough | Needs detailed vehicle model |
|---|---|---|
| Rough fleet size | Spreadsheet: task rate × cycle time / availability | No |
| Fleet size with variability, line starvation risk | Vehicles with travel times from a distance matrix, task queue, dispatch rule | Path network optional |
| Congestion, traffic rules, deadlocks, charging strategy | Path network with traffic control, battery model | Yes |
| Layout alternatives for paths and stations | Full path network | Yes |

State the chosen level in the spec card. A detailed network is expensive to build and to keep consistent with the layout.

## Data to Collect

- **Fleet**: vehicle types and groups, count per group, load capacity (units or containers per trip), which loads each type may carry.
- **Path network**: layout drawing, one-way and two-way segments, passing places, dead ends, docking points, lifts or doors on the route.
- **Kinematics**: speed loaded and empty, acceleration, speed limits by zone, turning or rotation time, positioning time.
- **Handling**: load and unload times per station type, whether loading is automatic or manual, waiting for operators.
- **Task generation**: what creates a transport request (consumption threshold or kanban, fixed schedule, call button, order list, empty container ready), and the data source for consumption rates.
- **Supply side**: where loads are picked (storage, supermarket, line output), how a request is paired with an available load, what happens when nothing is available.
- **Dispatch**: rule for choosing a vehicle (nearest idle, FIFO, earliest demand time, priority), task bundling for multi-load vehicles, preemption.
- **Traffic control**: intersections, single-lane sections, dead ends, deadlock avoidance.
- **Energy**: battery capacity, consumption per distance or time, charge thresholds, charging time and stations, opportunity charging.
- **Parking**: where idle vehicles go and when.
- **Availability**: failures, shifts, breaks.
- **Statistics required**: utilization by state (loaded travel, empty travel, handling, waiting, charging, parked, failed), task lead time from request to delivery, line-side starvation time, missed or late deliveries, path congestion (heatmap).

## Spec Card Questions per Decision Point

1. **Request trigger**: which event creates a request, for which load type and quantity, and how duplicate requests are prevented.
2. **Pairing**: how a request is matched with a supply load; what happens and **which event retries** when no load is available.
3. **Vehicle assignment**: candidate vehicles (group by load type), selection rule, bundling of several tasks into one trip.
4. **Route and traffic**: shortest path or fixed route, behavior at conflicts, deadlock rule.
5. **Delivery and return**: where the load is dropped, empty container return, what happens if the drop point is occupied.
6. **Charging and parking**: thresholds and target selection, interaction with pending tasks.

## Working With a Library

Vendor libraries (such as the line-feeding AGV library) ship task centers, fleet managers, pathfinding, traffic, charging, and parking controllers.

- Customize through the hook methods the library provides (methods named `User*` in the line-feeding library). Do not edit library internals.
- Do not copy library methods into project objects unless the project deliberately overrides them. An identical copy adds nothing and stops following library updates. Record every intentional override in the project `AGENTS.md` with the reason.
- Note the library version in `AGENTS.md`; behavior and parameters differ between versions.
- Read the library's own comments and interface lists before writing project code against it.

## Implementation Guidance

- **Event-driven retries**: when a request cannot be served, wait for the event that can change that (load arrives in storage, slot freed), for example a `waituntil` on a watchable attribute or a call from that event's control. Polling (`wait 5` then retry) delays service by up to the polling period and distorts starvation statistics by the same amount.
- **Data, not name parsing**: put load type, vehicle group, pick and drop locations in a material table. Do not derive vehicle groups by splitting object or type names in code.
- **One branch per mechanism**: left/right or line 1/2/3 variants that differ only in object references should share one method with parameters or a table, not mirrored copies.
- **Meaningful object names**: rename auto-generated names (`Conveyor72`, `Converter27`) to layout-based names before writing logic that references them.
- **Mode switches as parameters**: test or alternative modes belong in a parameter table or attribute documented in `AGENTS.md`, not scattered checkbox checks inside control logic.

## Validation

- First-order fleet size: `vehicles ≈ Σ(task rate × mean task cycle time) / availability`, per vehicle group. Compare with the simulated utilization.
- Run fleet-size sensitivity (N-1, N, N+1) and report line starvation time and task lead time for each.
- Check for vehicles stuck in the same state for long periods (deadlock or missing restart).
- Check that requests and deliveries balance over the run; a growing request queue means under-capacity or a pairing rule that never matches some types.

## Pitfalls Seen in Real Models

- Polling retry loops instead of event-driven retries.
- A computed value immediately overwritten (task type calculated, then forced to a constant), leaving dead logic that misleads readers.
- Variable names differing only in case (`Row` and `row`); SimTalk treats them as one variable, so one branch silently overwrites the other.
- `case` labels for objects that no longer exist after a layout change; those branches never run.
- Library methods copied unchanged into project frames.
- Request types for which no supply branch exists, so they are retried forever and counted as shortages.
