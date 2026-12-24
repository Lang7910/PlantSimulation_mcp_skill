# Build and edit in a window the user can watch

`scripts/plantsim_session.py` keeps one private Plant Simulation process connected across separate agent commands. A plain script loses its COM connection when it ends, and nothing can reconnect to the window it leaves behind.

Requires Windows, Python 3.10+ and `pywin32`. Tested with 2404.0006 and 16.0.14.

## Commands

Set `$s` to the full path of the script and `$dir` to a new, empty folder for this session.

```powershell
py $s start $dir --version 24.4 --model "D:\Projects\Line A\Line.spp"
py $s run $dir step.py
py $s status $dir
py $s stop $dir --save "D:\Projects\Line A\Line-buffer.spp"
```

- `start` copies the model into the session folder and opens the copy. `--new` starts an empty model. `--hidden` skips the window.
- `run` executes Python. Names defined in one step remain available in the next. Pass `-` to read the step from stdin. Each step and its result are kept in the folder as `step-0001.py` and `step-0001.json`.
- If `run` reports that a step is still running, do not send it again. Check `status`, then read its `.json` file.
- `stop` needs one choice: `--save` to a new file, `--leave-open` to hand the window to the user, or `--discard`. Ask before discarding. Use `--kill` only for a hung session. It ends this session's process and loses unsaved work.

## New models need a class library

The objects in a new model come from the user's Plant Simulation preference. When nothing is selected there, `NewModel` returns a model without `.MaterialFlow` or `.Models`, and `start --new` stops with an explanation. The user can fix this once: open **Manage Class Library**, select the objects and click **Apply to New Models**. Otherwise start from a saved blank model with `--model`. Do not edit the registry.

## Names available in a step

| Name | Purpose |
| --- | --- |
| `ps` | COM object, for `GetValue`, `SetValue`, `StepSimulation` and the rest |
| `e(simtalk, a, b)` | Run SimTalk with up to two arguments |
| `children(path)` | Names below a folder or Frame. The default is the class library root |
| `add(cls, parent, name, x, y)` | Create an object and return its path. Raises on a duplicate name |
| `connect(start, end)` | Connect two material flow objects |
| `check(source)` | Check Method syntax without running it |
| `put_method(path, source)` | Check, write and read back a Method |
| `simulate(controller, end)` | Reset, run and report `completed`, `time`, `failed`, `timed_out` and `errors`. Stops at a message box and adds its text to `errors` |
| `errors()` | New console messages with Method path and line |
| `dialogs(close)` | Texts of open message boxes. Pass `True` to dismiss boxes with a single button |
| `checkpoint(label)` | Save a numbered copy in the session folder |
| `folder`, `time` | Session folder and the Python `time` module |

## Example

First step, build the line. The short pauses let the user follow the work.

```python
M = ".Models.Model"
parts = [("Source", "In"), ("Station", "Weld"), ("Buffer", "Buf"), ("Station", "Check"), ("Drain", "Out")]
for i, (cls, name) in enumerate(parts):
    add(".MaterialFlow." + cls, M, name, 60 + 100 * i, 120)
    time.sleep(0.3)
for a, b in zip(parts, parts[1:]):
    connect(f"{M}.{a[1]}", f"{M}.{b[1]}")
ps.SetValue(M + ".Weld.ProcTime", 50.0)
ps.SetValue(M + ".Check.ProcTime", 60.0)
print(children(M))
```

Second step, add an exit control and save a checkpoint.

```python
add(".InformationFlow.Variable", M, "Done", 260, 220)
e(M + '.&Done.DataType := "integer"')
add(".InformationFlow.Method", M, "CountDone", 160, 220)
put_method(M + ".CountDone", "Done := Done + 1\n@.move")
e(f"{M}.Weld.ExitCtrl := {M}.&CountDone")
print(checkpoint("line built"))
```

Third step, run one hour and read the result.

```python
print(simulate(M + ".EventController", 3600))
print(ps.GetValue(M + ".Out.StatNumIn"))
```

Use `simulate(..., fast=False)` when the user wants to see the animation. Animated runs are much slower than fast runs and stop after `timeout` seconds, so use a short end time. `ps.StepSimulation(controller)` executes single events.

## Work in small steps

- Build one mechanism per step, read it back, and tell the user what changed. Save a checkpoint before changing working logic.
- The user may edit in the same window. Read current values again before each change and do not overwrite an edit without asking.
- Keep names, spec cards and change classes as required by `logistics-process-modeling` and `model-change-management`.

## Behavior that breaks naive COM scripts

- A SimTalk block is not a transaction. Statements before an error remain applied. Read back before repeating it.
- `createObject` renames a duplicate silently, for example `S2` becomes `S21`. `derive` with a name raises an error. `add` uses `derive`.
- `ExecuteSimTalk` is documented with three arguments. On 2404 the third one never arrives. A Python list arrives as void. Pass strings, or a JSON string parsed with `var j: json` and `j.parse(text)`.
- Assigning `Program` accepts broken source without an error. The failure appears when the Method runs. Use `put_method`.
- In SimTalk, `.Models.Model.CountDone` calls the Method and `.Models.Model.Done` reads the Variable's value. Write `.Models.Model.&CountDone` or `.Models.Model.&Done` to address the object itself.
- Some errors, such as a missing observer Method, appear only in a message box. The run waits at that point and the console log stays empty. `simulate` and `status` report the text.
- `check` finds syntax errors only. It does not confirm that objects exist, that types match or that the logic is right.
- With `SetNoMessageBox(1)`, closing the window drops unsaved changes without a prompt. The session keeps prompts on while the window is visible.
- `SaveModel` to another path leaves the window on its working file.
- A new Frame has no EventController.
- Models converted from old versions may keep class names such as `SingleProc` and `Line`. List `children(".MaterialFlow")` before using a class path.
