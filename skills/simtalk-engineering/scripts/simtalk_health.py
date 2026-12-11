#!/usr/bin/env python3
"""Read-only SimTalk code health report for a saved Plant Simulation .psfm snapshot.

Usage:
    python -I simtalk_health.py <snapshot.psfm> [--out report.md] [--top 15] [--long 150]

The script never writes into the snapshot. Findings are review prompts, not errors.
Encrypted method bodies are skipped.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

PROGRAM_RE = re.compile(r"^(?P<indent>\s*)Program:\s*(?P<rest>.*)$")
VALUE_RE = re.compile(r"^(?P<indent>\s+)Value:\s*(?P<rest>[|>].*)$")
CONDITION_RE = re.compile(r"^\s*(waituntil|stopuntil|if|elseif|while|until)\b(.*)$", re.IGNORECASE)
PRINT_RE = re.compile(r"^\s*(print|debug)\b", re.IGNORECASE)
RANDOM_RE = re.compile(r"\bz_\w+\s*\(")
ROOT_PATH_RE = re.compile(r"\broot\.[\w.]+")
CASE_LABEL_RE = re.compile(r'^\s*case\s+(.+)$', re.IGNORECASE)
STRING_RE = re.compile(r'"([^"]*)"')
OBJ_ATTR_RE = re.compile(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\.(?=[A-Za-z_~])")
CODE_HINT_RE = re.compile(r":=|\bend\b|\bif\b|\bwaituntil\b|\breturn\b|\(.*\)")
SPLIT_RE = re.compile(r"\s+(?:and|or)\s+", re.IGNORECASE)
# Assignment written with `=` (`obj.v_Part = part`). Saved run state shows SimTalk executes it as an
# assignment, but it reads like a comparison; flag for consistency with `:=`.
COMPARE_STMT_RE = re.compile(r"^\s*[A-Za-z_@?~][\w.@?~]*(?:\[[^\]]*\])?\s*=(?!=)")
STATEMENT_KEYWORDS = re.compile(r"^\s*(if|elseif|else|while|until|waituntil|stopuntil|return|case|when|var|param|for|repeat|switch|inspect|print|debug)\b", re.IGNORECASE)
# Built-in library and tool code that is not project code. Disable with --all.
DEFAULT_EXCLUDE_TOP = ("BasicObjects", "Tools", "TestModel")
DEFAULT_EXCLUDE_SEGMENTS = ("internal",)


def is_library_path(rel: str) -> bool:
    parts = rel.split("/")
    return parts[0] in DEFAULT_EXCLUDE_TOP or any(p.lower() in DEFAULT_EXCLUDE_SEGMENTS for p in parts[:-1])


@dataclass
class Method:
    path: str
    lines: list[str]
    stats: dict = field(default_factory=dict)


def _block_lines(raw: list[str], start: int, base_indent: int) -> list[str]:
    """Collect a YAML block scalar body starting after line index start."""
    body: list[str] = []
    content_indent: int | None = None
    for line in raw[start + 1:]:
        if not line.strip():
            body.append("")
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent <= base_indent:
            break
        if content_indent is None:
            content_indent = indent
        body.append(line[min(indent, content_indent):])
    while body and not body[-1].strip():
        body.pop()
    return body


def _method_attribute_name(raw: list[str], value_idx: int, indent: int) -> str | None:
    """Name of a method-type user-defined attribute whose `Value:` is at raw[value_idx], else None.

    Matches entries such as:
        $CustomAttributes:
        -
         Name: OnExit
         DataType: method
         Value: |+1
    """
    name = None
    is_method = False
    for line in reversed(raw[max(0, value_idx - 12):value_idx]):
        stripped = line.strip()
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent < indent or stripped == "-" or stripped.startswith("- "):
            break
        if cur_indent == indent:
            if stripped.startswith("Name:"):
                name = stripped.split(":", 1)[1].strip().strip('"')
            elif stripped == "DataType: method":
                is_method = True
    return (name or "method_attribute") if is_method else None


def _unquote_inline(rest: str) -> list[str]:
    rest = rest.strip()
    if rest.startswith('"') and rest.endswith('"') and len(rest) >= 2:
        text = rest[1:-1].encode("utf-8").decode("unicode_escape", errors="ignore")
        return [line for line in text.splitlines()] if text else []
    return []


def extract_methods(root: Path, include_library: bool = False) -> tuple[list[Method], int]:
    methods: list[Method] = []
    encrypted = 0
    for yaml_path in sorted(root.rglob("*.yaml")):
        if not include_library and is_library_path(yaml_path.relative_to(root).as_posix()):
            continue
        try:
            raw = yaml_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = yaml_path.relative_to(root).with_suffix("").as_posix()
        for i, line in enumerate(raw):
            match = PROGRAM_RE.match(line)
            if match:
                label = rel if not match.group("indent") else f"{rel}#line{i + 1}"
            else:
                match = VALUE_RE.match(line)
                attr = _method_attribute_name(raw, i, len(match.group("indent"))) if match else None
                if attr is None:
                    continue
                label = f"{rel}.{attr}"
            rest = match.group("rest").strip()
            if rest.startswith("[$"):
                encrypted += 1
                continue
            if rest.startswith("|") or rest.startswith(">"):
                body = _block_lines(raw, i, len(match.group("indent")))
            else:
                body = _unquote_inline(rest)
            if any(l.strip() for l in body):
                methods.append(Method(label, body))
    return methods, encrypted


def collect_object_names(root: Path) -> set[str]:
    """Object names from a snapshot directory, or from a text file listing object paths (one per line)."""
    names: set[str] = set()
    if root.is_file():
        for line in root.read_text(encoding="utf-8", errors="replace").splitlines():
            for part in Path(line.strip()).parts:
                names.add(Path(part).stem if part.endswith(".yaml") else part.removesuffix(".psfm"))
        return names
    for path in root.rglob("*"):
        if path.is_dir():
            names.add(path.name.removesuffix(".psfm"))
        elif path.suffix == ".yaml":
            names.add(path.stem)
    return names


def _strip_comment(line: str) -> str:
    in_str = False
    for idx, ch in enumerate(line):
        if ch == '"':
            in_str = not in_str
        elif not in_str and line.startswith("--", idx):
            return line[:idx]
    return line


def normalise(fragment: str) -> str:
    fragment = OBJ_ATTR_RE.sub("X.", fragment)
    return re.sub(r"\s+", " ", fragment).strip(" ()")


def analyse(methods: list[Method], names: set[str] | None, long_limit: int):
    long_conditions = []
    fragment_counts: Counter[str] = Counter()
    fragment_where: dict[str, set[str]] = defaultdict(set)
    fragment_display: dict[str, str] = {}
    prints = []
    compare_stmts = []
    commented = []
    stale_labels = []

    for m in methods:
        code_lines = 0
        root_paths = 0
        randoms = 0
        case_labels = 0
        in_block_comment = False
        block_start = 0
        dash_run: list[int] = []
        prev_code = ""

        def flush_dash_run():
            if len(dash_run) >= 3:
                commented.append((m.path, dash_run[0], f"{len(dash_run)} consecutive commented code lines"))
            dash_run.clear()

        for n, line in enumerate(m.lines, start=1):
            stripped = line.strip()
            if in_block_comment:
                if "*/" in stripped:
                    in_block_comment = False
                    if n - block_start >= 2:
                        commented.append((m.path, block_start, f"/* */ block, {n - block_start + 1} lines"))
                continue
            if stripped.startswith("/*") and "*/" not in stripped:
                in_block_comment = True
                block_start = n
                flush_dash_run()
                continue
            if stripped.startswith("--"):
                if CODE_HINT_RE.search(stripped[2:]):
                    dash_run.append(n)
                else:
                    flush_dash_run()
                continue
            flush_dash_run()
            if not stripped:
                continue
            code_lines += 1
            code = _strip_comment(line)
            root_paths += len(ROOT_PATH_RE.findall(code))
            randoms += len(RANDOM_RE.findall(code))
            continuation = re.search(r"(\band|\bor|\bnot|[,(+\-*/<>=])\s*$", prev_code, re.IGNORECASE)
            if not continuation and ":=" not in code and not STATEMENT_KEYWORDS.match(code) and COMPARE_STMT_RE.match(code):
                compare_stmts.append((m.path, n, stripped[:100]))
            if PRINT_RE.match(code):
                prints.append((m.path, n, stripped[:100]))
            case_match = CASE_LABEL_RE.match(code)
            if case_match:
                case_labels += 1
                if names is not None:
                    for label in STRING_RE.findall(case_match.group(1)):
                        label = label.strip()
                        if re.fullmatch(r"[A-Za-z_]\w*", label) and re.search(r"\d", label) and label not in names:
                            stale_labels.append((m.path, n, label))
            prev_code = code.rstrip()
            cond = CONDITION_RE.match(code)
            if cond:
                if len(code.strip()) > long_limit:
                    long_conditions.append((len(code.strip()), m.path, n, cond.group(1)))
                parts = [normalise(p) for p in SPLIT_RE.split(cond.group(2)) if p.strip()]
                for size in (3, 2):
                    for k in range(len(parts) - size + 1):
                        window = " and ".join(parts[k:k + size])
                        if "X." in window:
                            key = window.lower()  # SimTalk names are case-insensitive
                            fragment_display.setdefault(key, window)
                            fragment_counts[key] += 1
                            fragment_where[key].add(m.path)
        flush_dash_run()
        m.stats = {"code_lines": code_lines, "root_paths": root_paths, "randoms": randoms, "case_labels": case_labels}

    fragment_counts.display = fragment_display  # type: ignore[attr-defined]
    return long_conditions, fragment_counts, fragment_where, prints, commented, stale_labels, compare_stmts


def short(path: str) -> str:
    parts = path.split("/")
    return "/".join(parts[-3:]) if len(parts) > 3 else path


def render(root: Path, methods, encrypted, results, top: int, long_limit: int, names_checked: bool) -> str:
    long_conditions, fragment_counts, fragment_where, prints, commented, stale_labels, compare_stmts = results
    total_lines = sum(m.stats["code_lines"] for m in methods)
    repeated = [(c, f) for f, c in fragment_counts.items() if c >= 3]
    repeated.sort(reverse=True)
    # drop 2-clause fragments fully contained in an equally frequent 3-clause fragment
    kept = []
    for c, f in repeated:
        if any(c2 == c and f in f2 and f2 != f for c2, f2 in repeated):
            continue
        kept.append((c, f))

    out = [f"# SimTalk Health Report", "", f"Snapshot: `{root}`", ""]
    out += ["## Summary", "", "| Metric | Value |", "|---|---|"]
    out += [
        f"| Methods with code | {len(methods)} |",
        f"| Encrypted methods skipped | {encrypted} |",
        f"| Code lines | {total_lines} |",
        f"| Methods over 200 code lines | {sum(1 for m in methods if m.stats['code_lines'] > 200)} |",
        f"| Conditions over {long_limit} chars | {len(long_conditions)} |",
        f"| Condition fragments repeated 3+ times | {len(kept)} |",
        f"| Assignments written with `=` instead of `:=` | {len(compare_stmts)} |",
        f"| print/debug statements | {len(prints)} |",
        f"| Commented-out code regions | {len(commented)} |",
        f"| Hard-coded root paths | {sum(m.stats['root_paths'] for m in methods)} |",
        f"| Random-number calls | {sum(m.stats['randoms'] for m in methods)} |",
        f"| Case labels without matching object | {len(stale_labels) if names_checked else 'not checked'} |",
        "",
    ]

    out += ["## Longest Methods", "", "| Method | Code lines | case labels | root paths | random calls |", "|---|---|---|---|---|"]
    for m in sorted(methods, key=lambda x: -x.stats["code_lines"])[:top]:
        s = m.stats
        out.append(f"| `{short(m.path)}` | {s['code_lines']} | {s['case_labels']} | {s['root_paths']} | {s['randoms']} |")
    out.append("")

    out += [f"## Longest Conditions (> {long_limit} chars)", "", "| Chars | Method | Line | Keyword |", "|---|---|---|---|"]
    for length, path, n, kw in sorted(long_conditions, reverse=True)[:top]:
        out.append(f"| {length} | `{short(path)}` | {n} | {kw} |")
    out.append("")

    out += ["## Repeated Condition Fragments", "", "Object names normalised to `X`. Candidates for a helper (if) or monitor flag (waituntil).", "", "| Count | Methods | Fragment |", "|---|---|---|"]
    display = getattr(fragment_counts, "display", {})
    for c, f in kept[:top]:
        frag = display.get(f, f).replace("|", "\\|")
        out.append(f"| {c} | {len(fragment_where[f])} | `{frag[:160]}` |")
    out.append("")

    rnd = [m for m in methods if m.stats["randoms"]]
    out += ["## Random-Number Calls by Method", "", "| Method | Calls |", "|---|---|"]
    for m in sorted(rnd, key=lambda x: -x.stats["randoms"])[:top]:
        out.append(f"| `{short(m.path)}` | {m.stats['randoms']} |")
    out.append("")

    out += ["## Assignments Written With `=`", "", "Executed as assignments, but they read like comparisons. Prefer `:=`.", ""]
    out += [f"- `{short(p)}` line {n}: `{t}`" for p, n, t in compare_stmts[: top * 2]] or ["- none"]
    out.append("")

    out += ["## print / debug", ""]
    out += [f"- `{short(p)}` line {n}: `{t}`" for p, n, t in prints[: top * 2]] or ["- none"]
    out.append("")

    out += ["## Commented-Out Code", ""]
    out += [f"- `{short(p)}` line {n}: {t}" for p, n, t in commented[: top * 2]] or ["- none"]
    out.append("")

    if names_checked:
        out += ["## Case Labels Without Matching Object", "", "Possible leftovers from deleted objects or other projects. Confirm before deleting.", ""]
        out += [f"- `{short(p)}` line {n}: `\"{label}\"`" for p, n, label in stale_labels[: top * 3]] or ["- none"]
        out.append("")

    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("snapshot", type=Path, help="Path to a saved .psfm directory (or a copied subtree)")
    parser.add_argument("--names-from", type=Path, help="Directory, or text file of object paths, to collect object names from (default: snapshot)")
    parser.add_argument("--no-names", action="store_true", help="Skip the case-label name check")
    parser.add_argument("--out", type=Path, help="Write the Markdown report here instead of stdout")
    parser.add_argument("--all", action="store_true", help="Include built-in library/tool folders (BasicObjects, Tools, internal)")
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--long", type=int, default=150, help="Condition length threshold in characters")
    args = parser.parse_args(argv)

    root = args.snapshot.resolve()
    if not root.is_dir():
        print(f"Not a directory: {root}", file=sys.stderr)
        return 2
    methods, encrypted = extract_methods(root, include_library=args.all)
    names = None if args.no_names else collect_object_names((args.names_from or root).resolve())
    results = analyse(methods, names, args.long)
    report = render(root, methods, encrypted, results, args.top, args.long, names is not None)
    if args.out:
        args.out.write_text(report + "\n", encoding="utf-8")
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(report + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
