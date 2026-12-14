"""Shared, standard-library-only target selection for the local AgentSocket bridge."""

from __future__ import annotations

import hashlib
import importlib.util
import math
import os
import re
from dataclasses import dataclass, field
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
    _resolved_model: Path | None = field(default=None, init=False, repr=False)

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
        if self.model is not None:
            resolved = self.model.resolve(strict=True)
            if resolved.suffix.lower() != ".spp":
                raise ValueError("请指定已保存的 .spp 工作模型")
            object.__setattr__(self, "_resolved_model", resolved)

    @classmethod
    def for_model(cls, path: Path, **options) -> Target:
        # Keep the drive spelling for --model and for hashing modelFile.
        model = Path(os.path.abspath(path.expanduser()))
        return cls(model.parent, model=model, **options)

    @property
    def key(self) -> Path:
        directory = self._resolved_model.parent if self._resolved_model else self.directory
        return directory / KEY_NAME

    def _matches_file(self, bridge: str, identity: str) -> bool:
        """Accept the selected spelling or its pinned destination, never a remapped drive."""
        if self.model is None or self._resolved_model is None:
            return False
        try:
            current = self.model.resolve(strict=True)
            if str(current) != str(self._resolved_model) or not current.is_file():
                return False
        except (OSError, RuntimeError):
            return False
        # Windows Path equality folds case. modelFile hashes the original string.
        return any(
            hashlib.sha3_256(f"{path}\n{bridge}".encode()).hexdigest() == identity.lower()
            for path in {str(self.model), str(self._resolved_model)}
        )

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
            if not self._matches_file(bridge, str(identity)):
                return {
                    "ok": False,
                    "error": "model_mismatch",
                    "message": "在线实例与指定 .spp 的文件身份不符，请检查模型路径、大小写和端口。",
                }
        if self.model_id is not None and self.model_id != identity:
            return {"ok": False, "error": "model_id_mismatch", "message": "当前模型与指定的 modelId 不符。"}
        return status
