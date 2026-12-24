# SimTalk Patterns

Paste-ready building blocks. Adapt names, locations, and attribute names to the project; check that every attribute used exists in the project's classes. Code is written for SimTalk 2 (Plant Simulation 15+). For older versions, check syntax before delivering.

Place shared helpers in one administration object (for example a `Parameters` frame or object), and call them from classes through a reference attribute. Write in the project's existing convention.

## 1. Live "can accept" check (for `if`)

```
-- Can this conveyor accept an MU now? Live state; use in if, never in waituntil
param belt : object -> boolean
if belt = void
	return false
end
return belt.Empty and not belt.EntranceLocked and not belt.Failed
```

Usage keeps the original extra checks:

```
if CanTake(objA) and not objA.Pause
	objSucc := objA
elseif CanTake(objB) and not objB.Pause
	objSucc := objB
end
```

Class A when the extra checks are copied exactly.

## 2. Monitor process + boolean flag (for `waituntil`)

Add a boolean user-defined attribute, for example `v_Free`, to the conveyor class. Then a monitor method:

```
-- Keeps belt.v_Free in step with the live condition; flag is only for waituntil
param belt : object
while true
	belt.v_Free := belt.Empty and not belt.EntranceLocked and not belt.Failed
	waituntil belt.v_Free /= (belt.Empty and not belt.EntranceLocked and not belt.Failed) prio 3
end
```

Start one monitor per watched object at init:

```
var watched : object[] := [root.Line._RB010, root.Line._RB020, root.Line._RB030]
for var i := 1 to watched.dim
	&WatchFree.executeIn(0, watched[i])
next
```

Then: `waituntil objA.v_Free or objB.v_Free`.

Rules:

- Class B: the flag updates one event later than the live state.
- Use `CanTake` in `if`; use the flag only in `waituntil`.
- An object whose monitor was not started keeps `v_Free = false` and MUs wait forever there. After the change, run and check for stuck MUs.
- Never turn reservations (`v_currMU = void` and similar) into flags.
- Do not reuse an existing flag whose meaning differs (for example one that also includes return conveyors or maintenance states).

## 3. Random split helper

```
-- True with probability ratioPct (0-100); stream gives each decision point its own random stream
param ratioPct : real, stream : integer -> boolean
if ratioPct <= 0
	return false
elseif ratioPct >= 100
	return true
end
return z_uniform(stream, 0, 100) < ratioPct
```

- Give each decision point a fixed stream number (keep a list in the parameter table or `AGENTS.md`).
- Call it only in the branch that needs the draw.
- If the project already has a single-stream helper, keep using it and propose the stream parameter as a Class B change.

## 4. Least-loaded parallel lane

```
-- Choose the lane entry with the fewest MUs between entry and end; mustBeFree limits to entries that can accept now; void if none
param starts, ends : object[], maxSeg : integer, mustBeFree : boolean -> object
var best : object
var bestLoad : integer
for var k := 1 to starts.dim
	var entry : object := starts[k]
	if not mustBeFree or (entry.Empty and not entry.EntranceLocked and not entry.Failed)
		var rb : object := entry
		var load : integer := 0
		for var seg := 1 to maxSeg
			if rb = void
				exitloop
			end
			load += rb.NumMU
			if rb = ends[k]
				exitloop
			end
			rb := rb.succ
		next
		if best = void or load < bestLoad
			best := entry
			bestLoad := load
		end
	end
next
return best
```

- `succ` follows the first successor; lanes with branches inside need a different walk.
- Ties go to the first lane in `starts`; say so in the spec card.
- Array parameters must compile in the project's version; ask the user to compile once before replacing call sites.

## 5. Table-driven targets instead of `switch Name`

A table `t_Targets` with columns `Name` (string), `Targets` (string, comma-separated object paths, or a list column), `Rule` (string: `LeastLoaded`, `FirstFree`, `Ratio`), `Ratio` (real), `Stream` (integer).

```
-- Row index of this object in t_Targets, 0 if not configured
param tbl : object, objName : string -> integer
for var r := 1 to tbl.yDim
	if tbl["Name", r] = objName
		return r
	end
next
return 0
```

The chooser reads the row and applies the rule; adding a transfer car becomes a table row instead of a new `case`. Introduce this only with the user's agreement (structural change); migrate one decision point at a time and compare results.

## 6. Debug output switch

Create a global boolean variable `DebugPrint` (default false) in the administration frame:

```
if DebugPrint
	print "Release group", groupId, "at", root.EventController.SimTime
end
```

Remove prints that were only needed for one investigation.

## 7. Turn-around / send-back helper shape

When several branches perform the same "wait, move, turn, reset state" sequence, extract it once:

```
-- MU leaves forward conveyor into the return conveyor and turns around
param objPart, objConv, objBack : object
waituntil objBack.Empty and not objBack.EntranceLocked and not objBack.Failed
objPart.insert(objBack, objPart.Length)
-- project-specific turn and state calls go here
objPart.Stopped := false
```

Only replace branches whose wait condition and steps are identical; list the ones that differ.

## 8. Transfer dispatch: reserve first, then pick up

For transfer cars, lifts and cranes that serve several sources and targets. The device never carries an MU without a destination, so devices that feed each other cannot block in a circle. Tested on 2404 and 16.0 with failures and breaks.

Attributes: `Waiting` (list), `Targets` (list), `Busy` (boolean) and `Dest` (object) on the transfer. `NextTc` (object) on each source. `Booked` (integer) and `Feeder` (object) on each target. Each target has exactly one feeding transfer. `Init` assigns an empty `list[object]` to `Waiting` and clears `Busy` and `Booked`.

`Request` is the exit control of every source:

```
var tc: object := ?.NextTc
for var i := 1 to tc.Waiting.dim
	if tc.Waiting[i] = @
		return
	end
next
tc.Waiting.append(@)
Dispatch(tc)
```

`Dispatch` starts the first request that has a free target:

```
param tc: object
if tc.Busy or tc.Failed
	return
end
for var i := 1 to tc.Waiting.dim
	var mu: object := tc.Waiting[i]
	var goal: object := void
	if not mu.~.Failed
		goal := ChooseTarget(tc, mu)
	end
	if goal /= void
		tc.Waiting.cutRow(i)
		tc.Busy := true
		tc.Dest := goal
		goal.Booked += 1
		if not mu.move(tc)
			print "Pickup refused: ", mu, " to ", tc
			root.EventController.stop
		end
		return
	end
next
```

`ChooseTarget` applies the routing rule. A target is free when it works and has room for the MUs already on their way:

```
param tc: object, mu: object -> object
for var i := 1 to tc.Targets.dim
	var goal: object := tc.Targets[i]
	if not goal.Failed and goal.NumMU + goal.Booked < goal.Capacity
		return goal
	end
next
return void
```

`Deliver` is the exit control of the transfer:

```
@.move(?.Dest)
```

`OnFill` observes `NumMU` of every target. It releases the reservation on arrival and dispatches again when room appears:

```
param attr: string, old: any
var goal: object := ?
if goal.NumMU > old and goal.Booked > 0
	goal.Booked -= 1
	goal.Feeder.Busy := false
end
&Dispatch.executeIn(0, goal.Feeder)
```

`OnRepaired` observes `Failed` of every transfer, source and target that can fail. Failed objects take no part in dispatching, so the recovery has to start it again:

```
param attr: string, old: any
if ?.Failed
	return
end
for var r := 1 to Transfers.YDim
	&Dispatch.executeIn(0, Transfers[1,r])
next
```

- `Transfers` is a table with one transfer per row. Large models should wake only the transfers connected to the repaired object.
- When a target depends on something else, such as a zone limit or a reserved repair bay, name the event that frees it and call `Dispatch` there.
- A device that waits for a free target before it picks up adds its travel time to every cycle of the station it feeds. If its targets never depend on it, let it pick up one MU early and wait with it at the target. Do not do this for devices that feed each other.
