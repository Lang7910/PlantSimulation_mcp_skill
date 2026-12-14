"""Check or refresh the AgentSocket group from a local component source tree."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import sys


SKILLS = ("inspect", "modeling", "library", "diagnostics", "release")
CLIENTS = ("agent_socket.py", "browse_members.py", "watch_agent.py", "table_io.py", "run_experiment.py",
           "agent_batch.py", "spp_backup.py")
# First release, read operations, write operations. Review new operations before packaging.
GROUPS = (
    ("Base", "status list inspect get cell", "create set setcell connect delete"),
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
        raise ValueError("Cannot identify ASDispatch extensions or access checks. Review the protocol.")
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
        raise ValueError("Duplicate entry in the command groups or extensions.")
    for field, actual, expected in (
        ("extensions", set(extensions), set(all_ops) - base),
        ("Reads", reads, set(all_ops) - expected_writes),
        ("Writes", writes, expected_writes),
    ):
        if actual != expected:
            raise ValueError(f"{field} differs from GROUPS. Review permissions and skill coverage for {sorted(actual ^ expected)}")


def capabilities(version: str) -> str:
    def names(ops: str) -> str:
        return ", ".join(f"`{op}`" for op in ops.split()) or "—"

    lines = [
        f"# AgentSocket v{version} command matrix",
        "",
        "Grouped by first release. Check each capability against the live `status.extensions` list.",
        "Writes require user authorization and an editable menu. Ordinary writes require `canEdit=true` and a stopped simulation. During a run only an authorized pause with `canStop=true` is permitted.",
        "",
        "| First release | Reads | Writes |",
        "| --- | --- | --- |",
    ]
    for release, reads, writes in GROUPS:
        label = release if release == "Base" else "v" + release
        lines.append(f"| {label} | {names(reads)} | {names(writes)} |")
    lines += ["", "`init-key` creates a new local credential without a socket request. Preserve any existing key.", ""]
    return "\n".join(lines)


def planned_files(source: Path, skills: Path) -> tuple[str, dict[Path, str]]:
    heading = re.search(rf"^##\s+v({VERSION})(?=\s|$)", read(source / "README.md"), re.M)
    if not heading:
        raise ValueError("Component README lacks a version heading.")
    version = heading[1]
    dispatch = read(source / "simtalk" / "ASDispatch.simtalk")
    declared = re.search(rf'reply\["version"\]\s*:=\s*"({VERSION})"', dispatch)
    if not declared or declared[1] != version:
        raise ValueError("ASDispatch and README versions disagree. Check the release.")
    check_commands(dispatch)
    files = {}
    for name in SKILLS:
        path = skills / f"agentsocket-{name}" / "SKILL.md"
        text = read(path)
        old = VERSION_LINE.findall(text)
        if len(old) != 1:
            raise ValueError(f"{path} requires exactly one agentsocket-version field.")
        if tuple(map(int, version.split("."))) < tuple(map(int, old[0].split("."))):
            raise ValueError(f"Source v{version} predates skill v{old[0]}. Verify the source project.")
        files[path] = VERSION_LINE.sub(f'  agentsocket-version: "{version}"', text)
    inspect = skills / "agentsocket-inspect"
    files[inspect / "references" / "capabilities.md"] = capabilities(version)
    for filename in CLIENTS:
        path = source / filename
        text = read(path)
        if re.search(r"[0-9a-fA-F]{64}", text):
            raise ValueError(f"{filename} may contain a key. Sync stopped.")
        ast.parse(text, filename=filename)
        files[inspect / "scripts" / filename] = text
    return version, files


def sync(source: Path, skills: Path, update: bool = False) -> int:
    version, files = planned_files(source, skills)
    changed = [p for p, text in files.items() if not p.exists() or read(p) != text]
    for path in changed:
        print(f"{'Updated' if update else 'Pending'}  {path.relative_to(skills)}")
        if update:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(files[path], encoding="utf-8", newline="\n")
    print(f"AgentSocket v{version} · {len(SKILLS)} skills · differences: {len(changed)}")
    return int(bool(changed) and not update)


def component_files(source: Path, folder: Path, version: str, *, plant16: bool = False) -> dict[Path, bytes]:
    """Only distribute the versioned, exported class folder, never a model or a local key."""
    label = "AgentSocket-PS16.0" if plant16 else "AgentSocket"
    release = source / f"{label}-v{version}"
    asset = release / "AgentSocket.psobj"
    if asset.is_symlink() or source.resolve() not in asset.resolve().parents:
        raise ValueError("Use a release directory within the component project.")
    binary = asset.read_bytes()
    if not binary.startswith(bytes.fromhex("d0cf11e0a1b11ae1")) or len(binary) > 8_388_608:
        raise ValueError("Invalid class folder in the release directory.")
    if re.search(rb"(?:[0-9a-fA-F]\x00?){64}", binary):
        raise ValueError("The class folder may contain a key. Review the release.")
    for name in CLIENTS:
        if read(release / name) != read(source / name):
            raise ValueError(f"The release copy of {name} differs from the component source.")
    meta = {"version": version, "sha256": hashlib.sha256(binary).hexdigest()}
    if plant16:
        manifest = json.loads(read(release / "manifest.json"))
        if (manifest.get("platform") != "16.0.14" or manifest.get("component") != version
                or manifest.get("identityMode") != "bridgeRegistry"
                or manifest.get("sha256", {}).get(asset.name) != meta["sha256"]):
            raise ValueError("Check the 16.0.14 platform, version, identity mode and release digest.")
        if binary == (source / f"AgentSocket-v{version}" / asset.name).read_bytes():
            raise ValueError("The 2404 and 16.0 class exports must differ.")
        folder = folder / "ps16"
        meta.update(platform=manifest["platform"], identityMode=manifest["identityMode"])
    return {
        folder / asset.name: binary,
        folder / "AgentSocket.json": (json.dumps(meta, indent=2) + "\n").encode("ascii"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="AgentSocket component source directory")
    parser.add_argument("--skills", type=Path, default=Path("skills"), help="Skills directory in the repository")
    parser.add_argument("--components", type=Path, help="Also check or update the repository class folder, e.g. components")
    parser.add_argument("--plant16", action="store_true", help="Also verify the native 16.0.14 class folder")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Report differences only (default)")
    mode.add_argument("--update", action="store_true", help="Sync versions, command matrix, clients and observer")
    args = parser.parse_args()
    try:
        if args.plant16 and args.components is None:
            parser.error("--plant16 requires --components")
        artifacts = {}
        if args.components is not None:
            version, _ = planned_files(args.source, args.skills)
            artifacts = component_files(args.source, args.components, version)
            if args.plant16:
                artifacts.update(component_files(args.source, args.components, version, plant16=True))
        result = sync(args.source, args.skills, args.update)
        for path, data in artifacts.items():
            if not path.exists() or path.read_bytes() != data:
                print(f"{'Updated' if args.update else 'Pending'}  {path}")
                if args.update:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                else:
                    result = 1
        return result
    except (OSError, ValueError, SyntaxError) as exc:
        print(f"Sync stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
