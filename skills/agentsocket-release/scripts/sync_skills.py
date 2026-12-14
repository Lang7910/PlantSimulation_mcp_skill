"""Check or refresh the AgentSocket group from a local component source tree."""
from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import re
import sys


SKILLS = ("inspect", "modeling", "library", "diagnostics", "release")
CLIENTS = ("agent_socket.py", "browse_members.py", "watch_agent.py", "table_io.py", "run_experiment.py",
           "agent_batch.py", "spp_backup.py")
# First release, read operations, write operations. Review new operations before packaging.
GROUPS = (
    ("基础", "status list inspect get cell", "create set setcell connect delete"),
    ("1.1", "", "addattr addmethod"),
    ("1.2", "liblist", "libcreate"),
    ("1.3", "framelist frameinspect frameget framecell",
     "framecreate frameset framesetcell frameconnect frameinstantiate instantiate"),
    ("1.4", "members attributes methods controls custom getmany getall inheritance distribution", ""),
    ("1.4.1", "health errors", ""),
    ("1.5", "methodinfo methodcheck controlinfo", "methodcreate methodset bind unbind"),
    ("1.6", "tableinfo tableread", "tableformat tablewrite tableappend tableclear tableinsert tabledelete"),
    ("1.7", "simstate results", "simconfig simstart simstop simreset"),
    ("2.0", "batchcheck changes", "batch rollback portconnect"),
)
VERSION = r"\d+\.\d+(?:\.\d+)?"
VERSION_LINE = re.compile(rf'^  agentsocket-version: "({VERSION})"$', re.M)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def check_commands(dispatch: str) -> None:
    """Compare the advertised extensions and the actual pre-routing permission gate."""
    advertised = re.search(r'reply\["extensions"\]\s*:=\s*(\[[^\]]*\])', dispatch)
    gate = re.search(r'switch\s+op\b(.*?)return ASFail\("unknown_op"\)', dispatch, re.S)
    if not advertised or not gate:
        raise ValueError("无法识别 ASDispatch 的扩展或读写分支，请核对协议。")
    extensions = json.loads(advertised[1])
    reads, writes = set(), set()
    for block in re.split(r"(?m)^\s*case\s+", gate[1])[1:]:
        names, _, body = block.partition("\n")
        ops = json.loads(f"[{names}]")
        target = writes if re.search(r"\bif\s+not\s+canEdit\b", body) else reads
        target.update(ops)

    all_ops = [op for _, r, w in GROUPS for op in (r + " " + w).split()]
    expected_writes = {op for _, _, w in GROUPS for op in w.split()}
    base = set((GROUPS[0][1] + " " + GROUPS[0][2]).split())
    if len(set(all_ops)) != len(all_ops) or len(set(extensions)) != len(extensions):
        raise ValueError("命令分组或 extensions 中有重复项。")
    for field, actual, expected in (
        ("extensions", set(extensions), set(all_ops) - base),
        ("查询", reads, set(all_ops) - expected_writes),
        ("写入", writes, expected_writes),
    ):
        if actual != expected:
            raise ValueError(f"{field} 与 GROUPS 不一致，请复核权限和技能用法。差异 {sorted(actual ^ expected)}")


def capabilities(version: str) -> str:
    def names(ops: str) -> str:
        return "、".join(f"`{op}`" for op in ops.split()) or "—"

    lines = [
        f"# AgentSocket v{version} 命令对照",
        "",
        "按首次提供版本分组。对每个扩展单独核对在线 `status.extensions`，不按文件名推断。",
        "写入需要用户授权且菜单允许修改。普通写入要求 `canEdit=true` 且仿真停止。运行时只允许 `canStop=true` 的已授权暂停请求。",
        "",
        "| 首次提供 | 查询 | 写入 |",
        "| --- | --- | --- |",
    ]
    for release, reads, writes in GROUPS:
        label = release if release == "基础" else "v" + release
        lines.append(f"| {label} | {names(reads)} | {names(writes)} |")
    lines += ["", "`init-key` 只在本机生成新密钥，不是 Socket 请求。不要用它替换现有凭据。", ""]
    return "\n".join(lines)


def planned_files(source: Path, skills: Path) -> tuple[str, dict[Path, str]]:
    heading = re.search(rf"^##\s+v({VERSION})(?=\s|$)", read(source / "README.md"), re.M)
    if not heading:
        raise ValueError("组件 README 缺少版本标题。")
    version = heading[1]
    dispatch = read(source / "simtalk" / "ASDispatch.simtalk")
    declared = re.search(rf'reply\["version"\]\s*:=\s*"({VERSION})"', dispatch)
    if not declared or declared[1] != version:
        raise ValueError("ASDispatch 与 README 版本不一致，请核实发布版本。")
    check_commands(dispatch)
    files = {}
    for name in SKILLS:
        path = skills / f"agentsocket-{name}" / "SKILL.md"
        text = read(path)
        old = VERSION_LINE.findall(text)
        if len(old) != 1:
            raise ValueError(f"{path} 缺少唯一的 agentsocket-version 元数据。")
        if tuple(map(int, version.split("."))) < tuple(map(int, old[0].split("."))):
            raise ValueError(f"源版本 v{version} 早于技能 v{old[0]}，请确认项目。")
        files[path] = VERSION_LINE.sub(f'  agentsocket-version: "{version}"', text)
    inspect = skills / "agentsocket-inspect"
    files[inspect / "references" / "capabilities.md"] = capabilities(version)
    for filename in CLIENTS:
        path = source / filename
        text = read(path)
        if re.search(r"[0-9a-fA-F]{64}", text):
            raise ValueError(f"{filename} 可能含有密钥，已停止同步。")
        ast.parse(text, filename=filename)
        files[inspect / "scripts" / filename] = text
    return version, files


def sync(source: Path, skills: Path, update: bool = False) -> int:
    version, files = planned_files(source, skills)
    changed = [p for p, text in files.items() if not p.exists() or read(p) != text]
    for path in changed:
        print(f"{'更新' if update else '待同步'}  {path.relative_to(skills)}")
        if update:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[path], encoding="utf-8", newline="\n")
    print(f"AgentSocket v{version} · {len(SKILLS)} 个技能 · {len(changed)} 个文件有差异")
    return int(bool(changed) and not update)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="AgentSocket 组件项目目录")
    parser.add_argument("--skills", type=Path, default=Path("skills"), help="技能仓库中的 skills 目录")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="只检查差异（默认）")
    mode.add_argument("--update", action="store_true", help="同步版本、命令表、客户端及观察工具")
    args = parser.parse_args()
    try:
        return sync(args.source, args.skills, args.update)
    except (OSError, ValueError, SyntaxError) as exc:
        print(f"同步中止。{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
