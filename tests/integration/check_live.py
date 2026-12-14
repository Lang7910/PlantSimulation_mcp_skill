"""Opt-in integration checks for the isolated 2404 and 16.0 model fixtures."""

import asyncio
import json
import re
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main(model: Path, port: str, phase: str) -> None:
    if not __debug__ or phase not in ("readonly", "edit") or int(port) == 30012:
        raise ValueError("Use the isolated integration test runner.")
    if model.parent.parent != Path(tempfile.gettempdir()).resolve() or not re.fullmatch(
        "PlantRepoCheck-[0-9a-f]{32}", model.parent.name
    ):
        raise ValueError("Only an isolated test copy is permitted.")
    repo = Path(__file__).resolve().parents[2]
    args = ["-B", str(repo / "run_server.py"), "--model", str(model), "--port", port]
    config = StdioServerParameters(command=sys.executable, args=args, cwd=Path(__file__).parent)
    async with stdio_client(config) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        tools = {t.name for t in (await session.list_tools()).tools}
        assert tools == {"ps_status", "ps_help", "ps_query", "ps_edit"}, tools
        seen = set()

        async def invoke(tool, expect=None, **params):
            out = await session.call_tool(tool, params)
            assert not out.isError, (tool, str(out.content)[:400])
            reply = out.structuredContent or json.loads(out.content[0].text)
            if expect:
                assert not reply["ok"] and reply["error"] == expect, (tool, expect, str(reply)[:280])
            else:
                assert reply["ok"], (tool, params.get("operation"), str(reply)[:300])
                if tool != "ps_help":
                    seen.add(params.get("operation", "status"))
            return reply

        status = await invoke("ps_status")
        if not status["fileVerified"] or status["bridge"] != ".Models.Model.ProjectBridge":
            raise RuntimeError("The selected server did not confirm the disposable fixture")
        assert status["root"] == ".Models.Model"
        model_id = status["modelId"]
        root = status["rootUuid"]
        # The private 16.0 fixture uses a top-left 2D origin.
        y = -2 if status.get("platform") == "16.0" else 2
        if y < 0:
            assert status["identityMode"] == "bridgeRegistry"

        async def query(op, p=None, expect=None, **kw):
            return await invoke("ps_query", expect, operation=op, params=p or {}, model_id=model_id, **kw)

        objects = await query("list")
        controller = await query("inspect", {"path": "EventController"})
        t = await query("get", {"path": "EventController", "attr": "SimTime"})
        assert controller["object"]["uuid"] == status["controllerUuid"]
        print(
            phase,
            "verified",
            status["root"],
            status["version"],
            "nodes",
            objects["total"],
            "clock",
            t["value"],
            "tools",
            sorted(tools),
            flush=True,
        )

        async def edit(op, p, expect=None, **kw):
            assert status["fileVerified"] and status["bridge"] == ".Models.Model.ProjectBridge"
            return await invoke(
                "ps_edit", expect, operation=op, params=p, root_uuid=root, model_id=model_id, **kw
            )

        new = {"uuid": root, "kind": "Station", "name": "MCP工位", "xyz": [2, y, 0]}
        if phase == "readonly":
            assert not status["canEdit"]
            await edit("create", new, "read_only")
            assert (await query("list"))["total"] == objects["total"]
            return
        assert status["canEdit"] and not status["running"]
        station = (await edit("create", new))["object"]
        ref = {"path": new["name"], "uuid": station["uuid"]}
        assert (await query("inspect", ref))["object"]["uuid"] == station["uuid"]
        await edit("addattr", dict(ref, attr="AS_计数", type="integer", value=1))
        val = dict(ref, attr="AS_计数")
        assert (await query("get", val))["value"] == 1
        await edit("set", dict(val, value=2))
        assert (await query("get", val))["value"] == 2
        steps = [dict(val, op="set", expect=2, value=5)]
        snapshot = await query("batchcheck", {"steps": steps})
        await edit("batch", {"steps": steps, "match": snapshot["digest"]})
        assert (await query("get", val))["value"] == 5
        step = dict(val, op="set", expect=5, expectInherited=False, expectType="integer", value=2)
        preview = await query("batchcheck", {"steps": [step]})
        await edit("rollback", {"steps": [step], "match": preview["digest"]})
        assert (await query("get", val))["value"] == 2
        m = (await edit("methodcreate", {"name": "Probe", "xyz": [4, y, 0], "uuid": root}))["object"]
        method = {"path": "Probe", "uuid": m["uuid"]}
        rev = (await query("methodinfo", method))["revision"]
        program = "-> integer\nreturn 37"
        assert (await query("methodcheck", method, source_text=program))["valid"]
        await edit("methodset", dict(method, revision=rev), source_text=program)
        assert (await query("methodinfo", method))["source"].strip() == program
        assert not list(model.parent.glob(".agentsocket-*.simtalk"))
        # Member catalog and a fixed template method.
        await edit("addattr", dict(ref, attr="AS_TargetQty", type="integer", value=12))
        await edit("addmethod", dict(ref, attr="AS_Remaining"))
        for op in ["members", "attributes", "methods", "controls", "custom", "getall"]:
            await query(op, dict(ref, offset=0, limit=4))
        await query("getmany", dict(ref, attrs=["Label", "AS_TargetQty"]))
        await query("distribution", dict(ref, attr="ProcTime"))
        await query("inheritance", dict(ref, attr="ProcTime"))
        assert (await query("health"))["historyAvailable"]
        await query("errors")

        async def create(kind, name, x):
            item = (await edit("create", {"uuid": root, "kind": kind, "name": name, "xyz": [x, 2 * y, 0]}))[
                "object"
            ]
            return {"path": name, "uuid": item["uuid"]}

        work = await create("Station", "Work", 24)
        current = await query("methodinfo", method)
        await edit(
            "methodset",
            dict(method, revision=current["revision"]),
            source_text="var probeResult: integer := 1",
        )
        bindto = dict(work, slot="EntranceCtrl")
        assert not (await query("controlinfo", bindto))["bound"]
        assert (await edit("bind", dict(bindto, method="Probe", methodUuid=m["uuid"], expected="none")))[
            "bound"
        ]
        assert not (await edit("unbind", dict(bindto, expected=m["uuid"])))["bound"]
        # DataTable structure, rectangular writes and individual cells.
        tb = await create("DataTable", "ProbeTable", 8)
        await query("tableinfo", tb)
        await edit(
            "tableformat",
            dict(tb, columns=[{"name": "序号", "type": "integer"}, {"name": "名称", "type": "string"}]),
        )
        await edit("tablewrite", dict(tb, col=1, row=1, rows=[[1, "工位A"], [2, "工位B"]]))
        await query("tableread", dict(tb, col=1, row=1, width=2, height=2))
        assert (await query("cell", dict(tb, col=1, row=1)))["value"] == 1
        await edit("setcell", dict(tb, col=1, row=1, value=7))
        assert (await query("cell", dict(tb, col=1, row=1)))["value"] == 7
        await edit("tableappend", dict(tb, rows=[[3, "工位C"]]))
        await edit("tableinsert", dict(tb, axis="row", position=2))
        await edit("tabledelete", dict(tb, axis="row", position=2))
        await edit("tableclear", dict(tb, col=2, row=1, width=1, height=1))
        print("MCP catalog, bindings, table checks passed", flush=True)
        # A managed Frame class and a material path through the new instance.
        top = await query("liblist")
        folder = (
            await edit("libcreate", {"path": ".", "uuid": top["uuid"], "kind": "Folder", "name": "TestLib"})
        )["object"]

        async def derive(kind, name):
            return (
                await edit(
                    "libcreate", {"path": folder["path"], "uuid": folder["uuid"], "kind": kind, "name": name}
                )
            )["object"]

        gate = await derive("Frame", "Gate")
        cls = await derive("Station", "Task")
        scope = {"frame": gate["path"], "frameUuid": gate["uuid"]}
        parent = dict(scope, uuid=scope["frameUuid"])

        async def fc(kind, name, x):
            item = (await edit("framecreate", dict(parent, name=name, kind=kind, xyz=[x, y, 0])))["object"]
            return {"path": name, "uuid": item["uuid"]}

        inlet = await fc("Interface", "InputPort", 1)
        outlet = await fc("Interface", "OutputPort", 9)
        task = (
            await edit(
                "frameinstantiate",
                dict(parent, classPath=cls["path"], classUuid=cls["uuid"], name="Check", xyz=[4, y, 0]),
            )
        )["object"]
        task = {"path": "Check", "uuid": task["uuid"]}
        await query("framelist", scope)
        assert (await query("frameinspect", dict(scope, **task)))["object"]["uuid"] == task["uuid"]
        proc = dict(scope, **task, attr="ProcTime")
        updated = await edit("frameset", dict(proc, value=4))
        readback = await query("frameget", proc)
        assert readback["distribution"] == "Const" and readback["value"] == updated["value"], (
            updated,
            readback,
        )
        print("Class ProcTime readback:", repr(readback["value"]), flush=True)
        ftb = await fc("DataTable", "Checks", 12)
        pos = dict(scope, **ftb, col=1, row=1)
        await edit("framesetcell", dict(pos, value="已完成"))
        assert (await query("framecell", pos))["value"] == "已完成"
        for a, b in [(inlet, task), (task, outlet)]:
            await edit("frameconnect", dict(scope, **a, to=b["path"], toUuid=b["uuid"]))
        unit = (
            await edit(
                "instantiate",
                {
                    "uuid": root,
                    "classPath": gate["path"],
                    "classUuid": gate["uuid"],
                    "name": "Gate1",
                    "xyz": [12, y, 0],
                },
            )
        )["object"]
        feed = await create("Source", "Feed", 10)
        drain = await create("Drain", "Outlet", 28)
        await edit("set", dict(feed, attr="Path", value=".MUs.Part"))
        await edit("set", dict(feed, attr="Interval", value=2))
        await edit("set", dict(work, attr="ProcTime", value=5))

        async def port_ref(name):
            item = (await query("inspect", {"path": "Gate1." + name}))["object"]
            return {"path": item["path"], "uuid": item["uuid"]}

        for a, b in [(feed, await port_ref("InputPort")), (await port_ref("OutputPort"), work)]:
            await edit("portconnect", dict(a, to=b["path"], toUuid=b["uuid"], unitUuid=unit["uuid"]))
        await edit("connect", dict(work, to=drain["path"], toUuid=drain["uuid"]))
        print("MCP library, Frame class, instantiation and ports passed", flush=True)
        await edit("delete", ref)
        await query("inspect", ref, "not_found")
        events = await query("changes")
        print("Isolated MCP CRUD, batch, rollback, Method, request history:", events["latest"], flush=True)
        # Pause a real-time run, then verify the same line at full speed.
        ctrl = {"uuid": status["controllerUuid"]}
        before = await query("simstate", ctrl)
        await edit("simconfig", dict(ctrl, end=60, realtime=True, scale=1, ifState=before["stateToken"]))
        ready = await query("simstate", ctrl)
        await edit("simstart", dict(ctrl, ifState=ready["stateToken"]))
        for _ in range(50):
            state = await query("simstate", ctrl)
            if state["running"]:
                break
        assert state["running"]
        await edit("simstop", ctrl)
        for _ in range(50):
            state = await query("simstate", ctrl)
            if not state["running"]:
                break
        assert not state["running"]
        await edit("simreset", dict(ctrl, confirmReset=True, ifState=state["stateToken"]))
        await edit("simconfig", dict(ctrl, end=60, realtime=False))
        await edit("simstart", ctrl)
        for _ in range(80):
            state = await query("simstate", ctrl)
            if not state["running"] and state["simTime"] == 60:
                break
        assert not state["running"] and state["simTime"] == 60
        result = await query("results", dict(ctrl, paths=[feed["path"], work["path"], drain["path"]]))
        throughput = result["items"][-1]["state"]["StatNumIn"]
        assert throughput == 11, throughput
        await edit("simreset", dict(ctrl, confirmReset=True))
        expected = set(status["extensions"]) | {
            "status",
            "list",
            "inspect",
            "get",
            "cell",
            "create",
            "set",
            "setcell",
            "connect",
            "delete",
        }
        assert expected == seen, sorted(expected - seen)
        print("MCP: successful operation count", len(seen), "full 60s output", throughput, flush=True)


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]), timeout=90))
