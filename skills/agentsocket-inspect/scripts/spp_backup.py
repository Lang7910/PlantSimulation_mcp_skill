"""Backup and recover a saved Plant Simulation SPP into new local files, without COM or TCP."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

SCHEMA = "agentsocket-spp-v1"
OLE_HEADER = bytes.fromhex("d0cf11e0a1b11ae1")


def _local(path):
    path = Path(path)
    if str(path).startswith(("\\\\", "//")) or ":" in path.name or path.is_symlink():
        raise ValueError("请选择本机普通文件")
    path = path.resolve()
    if str(path).startswith(("\\\\", "//")) or path.suffix.lower() != ".spp":
        raise ValueError("仅处理本机已保存的 .spp 模型")
    return path


def _stamp(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def _transfer(source, writer=None):
    digest = hashlib.sha256()
    size = 0
    with source.open("rb") as src:
        first = _stamp(os.fstat(src.fileno()))
        if src.read(8) != OLE_HEADER or first[2] < 512:
            raise ValueError("文件没有预期的 Plant Simulation 2404 复合文档头")
        src.seek(0)
        for block in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(block)
            size += len(block)
            if writer is not None:
                writer.write(block)
        if first != _stamp(os.fstat(src.fileno())) or first != _stamp(source.stat()) or size != first[2]:
            raise ValueError("复制期间源模型发生变化")
    return {"bytes": size, "sha256": digest.hexdigest()}


def manifest_path(model):
    return model.with_suffix(model.suffix + ".sha256.json")


def verify(source):
    source = _local(source)
    manifest = manifest_path(source)
    if manifest.is_symlink() or manifest.stat().st_size > 8192:
        raise ValueError("校验清单无效")
    info = json.loads(manifest.read_text(encoding="utf-8-sig"))
    measured = _transfer(source)
    if (not isinstance(info, dict) or info.get("schema") != SCHEMA
            or any(info.get(k) != v for k, v in measured.items())):
        raise ValueError("备份校验失败")
    return measured


def make_copy(source, output, *, restore=False):
    """Keep the source untouched. Only clean up files exclusively created by this call."""
    source, output = _local(source), _local(output)
    manifest = manifest_path(output)
    if source == output or output.exists() or manifest.exists() or manifest.is_symlink():
        raise FileExistsError("请选择新的 .spp 名称及空闲的校验清单路径")
    expected = verify(source) if restore else _transfer(source)
    created = []
    try:
        with output.open("xb") as dst:
            created.append((output, _stamp(os.fstat(dst.fileno()))[:2]))
            copied = _transfer(source, dst)
            dst.flush()
            os.fsync(dst.fileno())
        if copied != expected or _transfer(output) != expected:
            raise ValueError("复制前后摘要不一致，请在模型保存完成后重试")
        info = dict(schema=SCHEMA, action="restore" if restore else "backup",
                    savedFile=source.name, created=datetime.now(timezone.utc).isoformat(), **expected)
        with manifest.open("x", encoding="utf-8", newline="\n") as f:
            created.append((manifest, _stamp(os.fstat(f.fileno()))[:2]))
            json.dump(info, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        if verify(output) != expected:
            raise ValueError("校验清单和副本不一致")
    except BaseException:
        for path, identity in reversed(created):
            try:
                if not path.is_symlink() and _stamp(path.stat())[:2] == identity:
                    path.unlink()
            except OSError:
                pass
        raise
    return dict(path=str(output), manifest=str(manifest), **info)


def main():
    p = argparse.ArgumentParser(description="仅复制磁盘中已保存的 SPP。无连接、无保存、无覆盖")
    cmds = p.add_subparsers(dest="op", required=True)
    for op in ("backup", "verify", "restore"):
        cmd = cmds.add_parser(op)
        cmd.add_argument("model", type=Path)
        if op != "verify":
            cmd.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        if args.op == "verify":
            result = verify(args.model)
        else:
            result = make_copy(args.model, args.out, restore=args.op == "restore")
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
