# Build a large model from data

Use this with [the shared window guide](shared-window.md) when a model has more than about 30 objects, several floors or its own control logic. The facts below were tested on 2404.0006. Those marked * were also tested on 16.0.14.

## Order of work

1. Agree on scope, simplifications and expected results. Use `logistics-process-modeling` for the process and the matching domain reference.
2. Put the design into data before opening Plant Simulation: objects with coordinates, connections, an equipment table and a route table. Check the data in plain Python. Every object needs an input and an output, names must be unique, and connectors must stay on one Frame.
3. Write one step file per layer: classes, one Frame at a time, tables and Methods, overview page. Keep SimTalk sources as separate text files and load them with `put_method`.
4. Run one hour, then one day, then the full period. Fix the step files and rebuild from the blank model instead of patching the session. A rebuild with 300 objects and 45 Methods takes about ten seconds, and the final model then contains no debugging leftovers.
5. Verify as described below, save under a new name, open the saved file and reproduce the result.

## Structure

- Derive project classes in `.UserObjects` and give them the attributes that the control logic needs. Build each floor or area as a Frame class in `.Models` and insert it into the root Frame.
- Set control references in `Init` on the instances. A path such as `.Models.Floor.&Request` written in a class moves MUs into the class Frame, not into the running instance.
- Let `Init` write all parameters from the equipment table. Users then change one table instead of hundreds of dialogs.
- `createAttribute(name, type)` accepts `list`, `table`, `object`, `method` and the basic types, but no arrays. Assign a typed list before `append`: `var l: list[object]`, `l.create`, `obj.Waiting := l`.
- Names such as `Next`, `Weight`, `EntryTime`, `log` and `list` are taken by the software. A failed `createAttribute` names no culprit, so report the name in your step.

## Layout

- Set the Frame's `ScalingFactor` (metres per pixel) first. Station icons keep about 32 pixels, so 0.15 suits 6 m pitches. Conveyors are drawn to scale.
- Draw a conveyor with corners by assigning a table. `Length` follows from the points. Writing a third row into the existing `SegmentsTable` fails.

```python
points = [(200, 300), (400, 300), (400, 500)]
rows = "\n".join(f"tb.writeRow(1,{i},{x},{y},20,0,0)" for i, (x, y) in enumerate(points, 1))
e(f"var tb: table[real,real,real,real,real]\ntb.create\n{rows}\n{belt}.SegmentsTable := tb")
```

- `frame.openDialog` opens the Frame window. `frame.ZoomFactor` sets its zoom. `Color` of a conveyor and `VectorGraphicsColor` of an MU take `makeRGBValue(r,g,b)`.
- A Comment shows its `Text`. A Display needs `Path`, `Comment` and `Active`. A Chart on a table needs `UseInputChannels := false`, `DataTable`, `DataRange`, `DataInColumn` and `Legend`.

## Calendars, failures and controls

- `ShiftCalendar.ShiftPlan` is a table with name, start, end, seven day flags and a pause string such as `12:00-13:00; 17:00-18:00`. Copy it to a local table, change it and assign it back. Attach it through `ShiftcalendarObject`.
- *Write `Availability`, `MTTR` and `FailureActive` in a Method named `reset`. When `init` sets the availability of an object for the first time, that run has no failures although `FailureActive` reads true.
- Observers are saved with the model. Check `getObservers` before `addObserver`, otherwise each `Init` adds another call.
- *A refused `move` stays queued and completes when the target becomes available. If the source pauses or fails in the meantime, the queued move is lost and the exit control runs again. Control logic must survive both cases. `simtalk-engineering` contains a tested dispatch pattern.

## Verify before reporting a number

- **Clock and output.** `completed` only proves that the clock arrived. A deadlocked model also reaches the end time. Check output per day.
- **Balance.** Bodies in minus bodies out must equal the bodies found in all objects. Carriers must keep their count. No object may exceed its capacity, and no reservation may be negative.
- **Switches.** Turn failures, calendar and rework off one at a time. If a switch changes nothing, it is not connected.
- **Direction and size.** Change one capacity at a time and compare with a hand calculation. Two 1,200 s stations handle six units per hour, so a 30 % rework share caps output near 20 per hour.
- **Several random variants and one long run.** Rare deadlocks need failures, breaks and time. Use at least 30 days.
- **Agreement with a reference is not proof.** A result can match while failures are inactive and another loss is counted twice. Report the match only after the checks above.
