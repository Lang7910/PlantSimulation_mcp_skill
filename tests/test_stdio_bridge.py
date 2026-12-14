"""Run the real stdio client/server against a disposable loopback protocol fixture."""

import asyncio
import hashlib
import json
import sys
from pathlib import Path
from socketserver import StreamRequestHandler, TCPServer
from threading import Thread

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from ps_mcp.live import client

ROOT = Path(__file__).resolve().parents[1]


class Fixture(StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        for line in self.rfile:
            if not line.startswith(b"\x1e") or not line.endswith(b"\n"):
                return
            body, secret = line[1:-1].rsplit(b" ", 1)
            if secret != self.server.key:
                return
            req = json.loads(body)
            self.server.calls.append(req)
            reply = {"ok": True, "id": req["id"]}
            if req["op"] == "status":
                reply.update(
                    protocol=1,
                    root=".Models.Model",
                    rootUuid="r",
                    bridge=".Models.Model.AgentSocket",
                    version="2.0",
                    bridgeUuid="b",
                    modelId=self.server.identity,
                    canEdit=True,
                    running=False,
                    extensions=[],
                )
            elif req["op"] == "get":
                reply["value"] = self.server.value
            elif req["op"] == "set":
                self.server.value = req["value"]
                if self.server.drop_receipt:
                    return
                reply["value"] = self.server.value
            else:
                return
            self.wfile.write(json.dumps(reply).encode() + b"\n")


async def exercise(plant, model):
    server = StdioServerParameters(
        command=sys.executable,
        args=[
            "-B",
            str(ROOT / "run_server.py"),
            "--model",
            str(model),
            "--port",
            str(plant.server_address[1]),
        ],
        cwd=ROOT / "tests",
    )
    async with stdio_client(server) as (reader, writer), ClientSession(reader, writer) as session:
        await session.initialize()
        names = {tool.name for tool in (await session.list_tools()).tools}
        assert names == {"ps_status", "ps_help", "ps_query", "ps_edit"}

        async def call(name, **args):
            response = await session.call_tool(name, args)
            assert not response.isError
            return json.loads(response.content[0].text)

        assert (await call("ps_help", operation="set"))["tool"] == "ps_edit"
        assert not plant.calls
        status = await call("ps_status")
        assert status["fileVerified"] and status["modelId"] == plant.identity
        pin = {"model_id": status["modelId"]}
        target = {"path": "工位", "uuid": "station", "attr": "Label"}
        assert (await call("ps_query", operation="get", params=target, **pin))["value"] == "初始"
        write = dict(operation="set", params=dict(target, value="已修改"), root_uuid="r", **pin)
        assert (await call("ps_edit", **write))["value"] == "已修改"
        assert (await call("ps_query", operation="get", params=target, **pin))["value"] == "已修改"
        assert all(
            req["rootUuid"] == "r" and req["modelId"] == plant.identity
            for req in plant.calls
            if req["op"] != "status"
        )

        plant.drop_receipt = True
        write["params"]["value"] = "回执丢失"
        unknown = await call("ps_edit", **write)
        assert unknown["error"] == "write_unconfirmed"
        assert unknown["requestId"] == plant.calls[-1]["id"]
        assert (await call("ps_query", operation="get", params=target, **pin))["value"] == "回执丢失"
        assert [r["op"] for r in plant.calls].count("set") == 2

        plant.identity = "0" * 64
        assert (await call("ps_edit", **write))["error"] == "model_mismatch"
        assert plant.calls[-1]["op"] == "status"


def test_stdio_only_dispatches_verified_operations_and_does_not_replay(tmp_path):
    model = tmp_path / "测试 项目.spp"
    model.touch()
    key_path = tmp_path / ".agentsocket.key"
    client.init_key(key_path)
    with TCPServer(("127.0.0.1", 0), Fixture) as plant:
        plant.key = key_path.read_bytes()
        plant.calls = []
        plant.value = "初始"
        plant.drop_receipt = False
        plant.identity = hashlib.sha3_256(f"{model.resolve()}\nb".encode()).hexdigest()
        worker = Thread(target=plant.serve_forever, daemon=True)
        worker.start()
        try:
            asyncio.run(asyncio.wait_for(exercise(plant, model), timeout=50))
        finally:
            plant.shutdown()
            worker.join(timeout=5)
