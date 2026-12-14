"""Shared, standard-library-only target selection for the local AgentSocket bridge."""

from __future__ import annotations

import hashlib
import importlib.util
import math
import re
from dataclasses import dataclass
from pathlib import Path


def _client():
    # The wheel maps the skill's original scripts to a private package. In an
    # unpacked checkout load the same client by absolute path, never from cwd.
    try:
        from ._client import agent_socket
    except ModuleNotFoundError as exc:
        if exc.name != "ps_mcp._client":
            raise
        path = Path(__file__).resolve().parents[1] / "skills/agentsocket-inspect/scripts/agent_socket.py"
        spec = importlib.util.spec_from_file_location("ps_mcp._agent_socket", path)
        if not spec or not spec.loader:
            raise ImportError("AgentSocket client missing") from exc
        agent_socket = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(agent_socket)
    return agent_socket


client = _client()
KEY_NAME = ".agentsocket.key"


@dataclass(frozen=True)
class Target:
    directory: Path
    port: int = 30012
    timeout: float = 5.0
    model: Path | None = None
    model_id: str | None = None

    def __post_init__(self):
        if not 1 <= self.port <= 65535 or not math.isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError("端口需为 1 至 65535，超时需为有限正数")
        if self.model_id is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", self.model_id):
            raise ValueError("请从 status 取得完整的 modelId")
        if not self.directory.is_dir():
            raise ValueError("模型目录不存在")
        if self.model is not None and (
            self.model.parent != self.directory
            or self.model.suffix.lower() != ".spp"
            or not self.model.is_file()
        ):
            raise ValueError("请指定已保存的 .spp 工作模型")

    @classmethod
    def for_model(cls, path: Path, **options) -> Target:
        model = path.expanduser().resolve()
        return cls(model.parent, model=model, **options)

    @property
    def key(self) -> Path:
        return self.directory / KEY_NAME

    def check_key(self) -> None:
        if self.key.is_symlink() or not self.key.is_file():
            raise ValueError("在模型目录找不到常规 .agentsocket.key 文件，请先运行 setup_project.py")
        with self.key.open("rb") as f:
            data = f.read(129)
        if len(data) > 128 or not re.fullmatch(rb"[0-9a-f]{64}", data.strip()):
            raise ValueError(".agentsocket.key 格式不正确，已保留原文件")

    def connect(self):
        self.check_key()
        return client.AgentSocket(self.port, self.key, self.timeout)

    def status(self, connection) -> dict:
        """A file selection is strict. Saves of different copies can share root UUIDs."""
        status = connection.request("status")
        if not status["ok"]:
            return status
        identity = status.get("modelId")
        if self.model is not None:
            bridge = status.get("bridgeUuid")
            if not identity or not bridge:
                return {
                    "ok": False,
                    "error": "identity_unavailable",
                    "message": "此组件无法校验文件身份。旧版可按模型目录连接并人工核对实例。",
                    "root": status.get("root"),
                    "bridge": status.get("bridge"),
                }
            digest = hashlib.sha3_256(f"{self.model}\n{bridge}".encode()).hexdigest()
            if not self.model.is_file() or digest != str(identity).lower():
                return {
                    "ok": False,
                    "error": "model_mismatch",
                    "message": "在线实例与指定 .spp 的文件身份不符，请检查模型路径、大小写和端口。",
                }
        if self.model_id is not None and self.model_id != identity:
            return {"ok": False, "error": "model_id_mismatch", "message": "当前模型与指定的 modelId 不符。"}
        return status
