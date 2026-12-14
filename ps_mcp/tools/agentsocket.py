"""Live MCP tools. One status preflight and at most one operation per connection."""

from __future__ import annotations

import secrets
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from ..live import Target, client
from ..operations import BASE, describe, parameters


def failure(code: str, message: str, **fields) -> dict:
    return dict(ok=False, error=code, message=message, **fields)


def gate(
    status: dict, op: str, *, edit: bool, root_uuid: str | None, model_id: str | None, params: dict
) -> dict | None:
    if status.get("protocol") != 1 or not status.get("rootUuid") or not status.get("bridge"):
        return failure("invalid_status", "无法核对当前模型及协议，请检查 ps_status。")
    extensions = status.get("extensions", [])
    if op not in BASE and (not isinstance(extensions, list) or op not in extensions):
        return failure("extension_unavailable", "当前组件没有声明此扩展。", operation=op)
    if model_id is not None and status.get("modelId") != model_id:
        return failure("model_id_mismatch", "当前模型与上次确认的文件身份不符。")
    if op == "errors" and status.get("historyAvailable") is not True:
        return failure("history_unavailable", "当前组件未提供请求错误历史。")
    if op in ("changes", "batch", "rollback") and status.get("changesAvailable") is not True:
        return failure("changes_unavailable", "当前组件未提供写入记录。")
    if not edit:
        return None
    if not root_uuid or root_uuid != status["rootUuid"]:
        return failure("root_uuid_mismatch", "请重新确认目标根 Frame 的 UUID。")
    if status.get("modelId") and model_id is None:
        return failure("model_id_required", "写入需要先从 ps_status 核对并提供 model_id。")
    if op.startswith("sim") and params["uuid"] != status.get("controllerUuid"):
        return failure("controller_uuid_mismatch", "请重新核对 controllerUuid。")
    if op == "simstop":
        if status.get("canStop") is not True or status.get("running") is not True:
            return failure("cannot_stop", "实例当前不可暂停。")
    elif status.get("running") is not False:
        return failure("model_busy", "模型正在运行或状态未知，请先核实。")
    elif status.get("canEdit") is not True:
        return failure("read_only", "实例未开放修改。菜单和运行状态由使用者控制。")
    return None


class Bridge:
    def __init__(self, target: Target, read_only: bool = False):
        self.target = target
        self.read_only = read_only

    def call(
        self,
        operation: str,
        params: dict | None = None,
        *,
        edit: bool = False,
        root_uuid: str | None = None,
        model_id: str | None = None,
        source_text: str | None = None,
    ) -> dict:
        if edit and self.read_only:
            return failure("read_only", "MCP 以只读模式启动。")
        try:
            payload = parameters(operation, params, edit=edit, source_text=source_text)
        except (TypeError, ValueError, RecursionError) as exc:
            return failure("invalid_arguments", str(exc))
        request_id = None
        try:
            with self.target.connect() as connection:
                status = self.target.status(connection)
                if not status["ok"]:
                    return status
                blocked = gate(
                    status, operation, edit=edit, root_uuid=root_uuid, model_id=model_id, params=payload
                )
                if blocked:
                    return blocked
                if operation == "status":
                    return dict(status, mcpReadOnly=self.read_only, fileVerified=self.target.model is not None)
                payload["rootUuid"] = status["rootUuid"]
                if status.get("modelId"):
                    payload["modelId"] = status["modelId"]
                # Measure the actual encoded frame with fixed-width placeholders. A local
                # size rejection is definitive and must not be reported as a lost receipt.
                sizing = {**payload, "op": operation, "id": "0" * 16}
                if source_text is not None:
                    sizing.update(token="0" * 32, sha3="0" * 64)
                try:
                    client.encode_request(sizing, b"0" * 64)
                except ValueError as exc:
                    return failure("invalid_arguments", str(exc))
                request_id = secrets.token_hex(8)
                if source_text is not None:
                    return connection.method_source(operation, source_text, request_id=request_id, **payload)
                return connection.request(operation, request_id=request_id, **payload)
        except (OSError, ValueError, OverflowError, RecursionError) as exc:
            if edit and request_id is not None:
                return failure(
                    "write_unconfirmed",
                    "未确认写入结果。先按请求编号查 changes 并回读目标，禁止自动重试。",
                    requestId=request_id,
                    operation=operation,
                    detail=str(exc),
                )
            return failure(
                "connection_failed" if request_id is None else "request_failed",
                str(exc),
                hint="检查实例 Socket、端口、同目录密钥和模型访问权限。不会自动切换 COM。",
            )


def register_tools(mcp: FastMCP, bridge: Bridge) -> None:
    read = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
    write = ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False
    )

    @mcp.tool(annotations=read)
    def ps_status() -> dict:
        """First live call. Verify root, bridge, rootUuid, modelId, mode, running and extensions.
        fileVerified indicates a verified .spp path. The user controls Socket, menu and saving.
        """
        return bridge.call("status")

    @mcp.tool(annotations=read)
    def ps_help(operation: str = "") -> dict:
        """Offline AgentSocket directory. Omit operation to list commands, or supply one for
        required and optional params. Always check live extensions separately via ps_status.
        """
        return describe(operation, read_only=bridge.read_only)

    @mcp.tool(annotations=read)
    def ps_query(
        operation: str,
        params: dict[str, Any] | None = None,
        model_id: str | None = None,
        source_text: str | None = None,
    ) -> dict:
        """Read from the open instance. Examples: list with {}, inspect with {"path":"Station"},
        get with {"path":"Station","attr":"ProcTime"}. Use ps_help for more. Pass model_id from
        ps_status to pin the file. Only methodcheck accepts optional source_text via a temporary
        local file. Check valid and individual item errors. Query pages using offset and next.
        """
        return bridge.call(operation, params, model_id=model_id, source_text=source_text)

    if bridge.read_only:
        return

    @mcp.tool(annotations=write)
    def ps_edit(
        operation: str,
        root_uuid: str,
        params: dict[str, Any],
        model_id: str | None = None,
        source_text: str | None = None,
    ) -> dict:
        """Authorized changes only. Use ps_status first. Pass rootUuid as root_uuid and, on v2,
        modelId as model_id. Read the target and supply its uuid in params. See ps_help for the
        exact fields. Only methodset accepts reviewed source_text. Verify by reading back.
        Batch requests can partially apply and do not write a local recovery journal.
        Never retry uncertain writes automatically. The user saves the model.
        """
        return bridge.call(
            operation, params, edit=True, root_uuid=root_uuid, model_id=model_id, source_text=source_text
        )
