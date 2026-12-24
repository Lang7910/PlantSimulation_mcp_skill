# Paint Shop

Reference for modeling automotive and similar paint shops: masking, spray booths, ovens, sanding, finesse, repair, sealing or waxing lines, colour sorting stores and skid circulation.

Use it during the data audit and when writing spec cards. Project facts (takts, lane counts, object paths) belong in the project `AGENTS.md`.

## Decide the Abstraction First

| Study question | Usually enough | Needs detailed model |
|---|---|---|
| Line capacity | Takt stations, continuous lines with pitch, availability, buffers | No |
| Buffer and sorting store size | Lanes with capacity, sorting rules, colour mix | Store positions if crane time matters |
| Colour batch size and purge loss | Release rule at the store, body sequence at the booth | Booth colour change time per station |
| Transfer car or lift bottlenecks | One object per device with travel times and reservations | Shared rails and interlocks |
| Number of skids | Closed skid loop with loading, unloading and empty storage | Stacking and washing if they limit supply |

Coating quality, oven curves and staffing are normally outside the scope. State this in the spec card.

## Data to Collect

- **Process list**: station or line, takt, line speed, pitch, capacity, availability, MTTR, calendar. Check which takts already include the conveyor movement into the station.
- **Continuous lines**: wipe zones, automatic spray zones, ovens, finesse and inspection lines have length, speed and pitch. Takt = pitch / speed.
- **Layout**: floor levels, conveyor lengths and speeds, transfer cars, turntables, lifts, and which moves cross floors.
- **Ovens**: length, speed, pitch and the rule that prevents a stopped oven with bodies inside.
- **Colour sorting**: store positions, crane times, start stock, reserve, minimum batch, maximum wait, colour mix.
- **Routes with shares**: two-tone and offline masking, spot repair, heavy repair, audits, light tunnel. Record where the decision is made and where the body returns.
- **Carriers**: body skids, paint skids, exchange points, fleet size, empty storage, washing.
- **Operating time**: shifts, breaks, and what continues during breaks. Agree whether throughput refers to calendar hours or net working hours.

## Spec Card Questions per Decision Point

1. **Store entry**: which aisle, by colour or by fill level? What happens when one aisle is full?
2. **Release to the booth**: when does a new colour batch start, how is the reserve treated, and how is the order kept when two aisles merge?
3. **Oven gate**: which positions count toward the limit, including bodies in transit? Which event frees one?
4. **Lane choice**: least loaded, fixed share or priority? Is there a reserved lane?
5. **Shared lifts and transfer cars**: which flows share the device, and can a body wait on it for a position that needs the same device?
6. **Quality decision**: is the share drawn once per body? Can a returned body be selected again?
7. **Repair bay**: is the bay reserved before the body enters the repair area?
8. **Skid supply**: what happens at loading when no empty skid is available?

## Implementation Skeleton

- Merge conveyors that only move bodies into one conveyor per route section and keep the original travel time. Keep every takt position as its own station.
- Model a continuous line as one conveyor with line speed, unlimited capacity and a minimum gap of pitch minus skid length.
- Put all stations into an equipment table and all device targets into a route table. `Init` applies both.
- Give each transfer car, lift and crane the reservation pattern in `simtalk-engineering` (`references/patterns.md`, section 8). Cross-floor moves then need no connectors.
- Count an oven zone as the sum of present and reserved positions from the oven entry to the end of the store behind it. The limit must not exceed the capacity behind the oven plus the oven itself.
- Carry body data (type, colour, entry time) on the body and routing data (mission, reserved bay, release number) on the skid. Clear the skid data when it takes a new body.
- Record the release order as a number on the skid. The merge behind the store accepts only the next number.

## Validation

- Calculate the takt limit of every section in units per hour. Multiply the availabilities of stations that follow each other without a buffer. The result should lie between the lowest limit and that product.
- Turn failures off. The bottleneck should then run close to its theoretical takt. If it does not, look for transfer time added to the station cycle.
- Check that bodies never stop inside the oven because of a full store.
- Compare batch sizes at the booth with the minimum batch. Smaller batches at the booth mean that the rule or the merge order is broken.
- Raise the repair share until the repair area saturates, then compare with its hand-calculated capacity. The main line may slow down but must not lock.
- Reduce the skid fleet until output falls. The critical number should be near the usual work in progress plus the loop content.

## Common Pitfalls

- Net throughput divided by calendar hours in one table and by working hours in another.
- Station takt entered in full although the original includes conveyor movement. One 10 s transfer per 100 s takt costs about 9 %.
- Finished bodies and bodies waiting for the next step sharing one position, each waiting for the other to leave.
- Repair bodies admitted without a reserved bay, blocking the return route.
- A break or failure during a crane pickup that loses the move while the device stays marked as busy. The whole store then stops.
- Quality shares drawn again at every blocked attempt, which raises the real share.
