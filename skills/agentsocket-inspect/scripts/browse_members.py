"""Export a searchable, offline member catalog using read-only AgentSocket v1.4 requests."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import sys

from agent_socket import AgentSocket, DEFAULT_KEY


def capture(client: AgentSocket, path: str, *, frame=None, uuid=None, trace=False):
    def checked(reply):
        if not reply["ok"]:
            raise RuntimeError(reply.get("error", "查询失败"))
        return reply

    status = checked(client.request("status"))
    if not {"members", "getall", "inheritance"} <= set(status.get("extensions", [])):
        raise RuntimeError("当前接口没有 v1.4 成员查询命令，请先更新类上的 ASDispatch")
    args = {"path": path}
    if frame:
        cls = checked(client.request("frameinspect", path=".", frame=frame))["object"]
        args.update(frame=frame, frameUuid=cls["uuid"])
    if uuid:
        args["uuid"] = uuid
    obj = checked(client.request("frameinspect" if frame else "inspect", **args))["object"]
    args["uuid"] = obj["uuid"]
    catalog = checked(client.query_all("members", **args))["items"]
    results = checked(client.query_all("getall", **args))["items"]
    values = {v["name"]: v for v in results}
    if (len(values) != len(results) or len({m["name"] for m in catalog}) != len(catalog)
            or {m["name"] for m in catalog if m["readable"]} != set(values)):
        raise RuntimeError("采集期间成员发生变化，请重新查询")
    for item in catalog:
        v = values.get(item["name"])
        if v:
            item.update(v)
            if trace and v.get("inherited"):
                link = checked(client.request("inheritance", **args, attr=item["name"]))
                if link.get("inherited") != v.get("inherited") or link.get("value") != v.get("value"):
                    raise RuntimeError(f"{item['name']} 的继承状态或数值已变更")
                item["source"] = link["source"]
                item["chain"] = link["chain"]
    end = checked(client.request("status"))
    if status["rootUuid"] != end["rootUuid"] or status["bridge"] != end["bridge"]:
        raise RuntimeError("采集期间模型发生变化")
    return obj, catalog, status.get("simTime"), end.get("simTime")


def render(data, source):
    obj, catalog, start, end = data
    kinds = {"method": "方法", "control": "控制引用", "attribute": "属性",
             "distribution": "时间分布", "unclassified": "未分类"}
    filters = {"read": "可读", "write": "可写", "method": "方法", "control": "控制引用",
               "distribution": "时间分布", "custom": "自定义", "inherited": "继承", "unclassified": "未分类"}
    counts = Counter()
    rows = []
    for item in sorted(catalog, key=lambda m: m["name"].casefold()):
        name, kind = item["name"], item["kind"]
        tags = {kind}
        for field, tag in (("readable", "read"), ("writable", "write"), ("custom", "custom"), ("inherited", "inherited")):
            if item.get(field):
                tags.add(tag)
        counts.update(tags)
        dtype = item["type"]
        if kind == "method":
            dtype = f"({item['parameters']}) → {item['returnType']}"
        label = ("自定义" if item["custom"] else "") + kinds.get(kind, kind)
        access = "读写" if item["writable"] else "只读" if item["readable"] else "仅目录"
        owner = "—"
        if item.get("inherited"):
            owner = item.get("source", "继承")
        elif item.get("canInherit"):
            owner = "本对象"
        elif item.get("canInherit") is False:
            owner = "不可继承"
        hint = " ← ".join(step["path"] for step in item.get("chain", []))
        if item.get("error"):
            shown = item["error"]
        elif "value" not in item:
            shown = "未调用" if kind == "method" else "—"
        elif item["value"] is None:
            shown = "未绑定" if kind == "control" else "VOID"
        elif isinstance(item["value"], str) and item["value"]:
            shown = item["value"]
        else:
            shown = json.dumps(item["value"], ensure_ascii=False)
        if "distribution" in item:
            shown = f"{item['distribution']}  ·  {shown}"
        columns = [name, label, dtype, shown, owner, access]
        cells = "".join(f'<td title="{escape(hint if i == 4 and hint else value)}">{escape(value)}</td>'
                        for i, value in enumerate(columns))
        rows.append(f'<tr data-tags="{escape(" ".join(sorted(tags)))}">{cells}</tr>')
    options = "".join(f'<option value="{key}">{label} · {counts[key]}</option>'
                      for key, label in filters.items() if counts[key])
    total = len(rows)
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
    clock = f"{start} 秒" if start == end else f"{start} 至 {end} 秒"
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(obj['name'])} · AgentSocket 成员浏览</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f3f6fa;color:#112e40;font:14px/1.55 "Segoe UI","Microsoft YaHei",sans-serif}}
main{{max-width:1600px;padding:24px 3vw;margin:auto}}header{{display:flex;flex-wrap:wrap;gap:18px;justify-content:space-between;align-items:center}}
h1{{font-size:28px;margin:4px 0}}small{{font-size:13px;color:#097266;font-weight:650}}p{{margin:5px 0;color:#496276}}
.stats{{display:flex;gap:24px;flex-wrap:wrap}}.stats span{{color:#496276}}b{{display:block;color:#0b5467;font-size:25px}}
nav{{display:flex;gap:10px;align-items:center;margin:20px 0 12px;flex-wrap:wrap}}input,select{{background:white;color:inherit;font:inherit;border:1px solid #b6c7d3;border-radius:6px;padding:9px 13px;max-width:100%}}input{{width:365px}}output{{margin-left:auto;font-weight:650}}
section{{overflow:auto;max-height:62vh;background:white;border:1px solid #d6e1e9;border-radius:8px}}
table{{border-spacing:0;width:100%;text-align:left}}td,th{{padding:10px 14px;border-bottom:1px solid #e3eaf0;max-width:330px;overflow-wrap:anywhere}}
th{{position:sticky;top:0;z-index:1;background:#12394e;color:white;font-size:13px;white-space:nowrap}}td:first-child{{font:600 14px Consolas,monospace;min-width:185px}}
td:nth-child(2),td:last-child{{white-space:nowrap;font-size:13px;color:#526c80}}td:nth-child(4){{white-space:pre-wrap;min-width:130px}}
tr[data-tags~="read"] td:nth-child(4),tr[data-tags~="write"] td:last-child{{color:#006d5d;font-weight:650}}
td:nth-child(3),td:nth-child(5){{font:13px/1.6 Consolas,"Microsoft YaHei",monospace}}tr:nth-child(even){{background:#f7fafc}}tr:hover{{background:#e2f4f1}}
footer{{font-size:13px;margin-top:14px}}@media print{{section{{max-height:none;overflow:visible}}nav{{display:none}}th{{position:static;color:#111}}}}
</style></head><body><main><header><div><small>AGENTSOCKET　/　v1.4　·　{escape(obj["kind"])}</small>
<h1>{escape(obj['path'])}</h1><p>直接来源　{escape(obj.get("origin") or "无")}　·　{escape(source)}</p></div>
<div class="stats"><span><b>{total}</b>成员</span><span><b>{counts['read']}</b>可读</span><span><b>{counts['method']}</b>方法</span><span><b>{counts['control']}</b>控制引用</span><span><b>{counts['write']}</b>可写</span></div></header>
<nav><input type="search" aria-label="搜索成员" placeholder="搜索名称、类型、读数或来源，例如 ProcTime"><select aria-label="成员类别"><option value="">全部成员</option>{options}</select><output>{total} / {total}</output></nav>
<section><table><thead><tr><th>成员</th><th>类别</th><th>类型或签名</th><th>采集值</th><th>生效来源</th><th>接口能力</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section><footer>
<p>采集于 {now} UTC+8，仿真时钟 {escape(clock)}。此页是离线记录。分页查询跨多个请求，运行时各页可能处于不同仿真时刻。</p>
<p>控制引用包含在可读项中。分布显示类型和配置文本。已追踪的来源可悬停查看继承路径。可写表示字段支持修改，实际权限还取决于菜单和仿真状态。本次只查询，未调用目录中的方法。</p>
<p>对象 UUID　{escape(obj['uuid'])}</p></footer></main>
<script>
const q=document.querySelector("input"),f=document.querySelector("select"),o=document.querySelector("output"),rows=[...document.querySelectorAll("tbody tr")];
function filterRows(){{let n=0;const term=q.value.trim().toLowerCase();for(const r of rows){{r.hidden=!(r.textContent.toLowerCase().includes(term)&&(!f.value||r.dataset.tags.split(" ").includes(f.value)));if(!r.hidden)n++}}o.textContent=n+" / "+rows.length;document.querySelector("section").scrollTop=0}}
q.addEventListener("input",filterRows);f.addEventListener("change",filterRows);
</script></body></html>"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="只读导出对象成员、接口读数和来源。文件可能包含模型数据，请妥善保管。")
    parser.add_argument("path", help="对象路径，例如 加工A")
    parser.add_argument("--out", type=Path, required=True, help="新 HTML 文件，不覆盖已有文件")
    parser.add_argument("--trace", action="store_true", help="对继承字段逐一追踪生效来源")
    parser.add_argument("--frame")
    parser.add_argument("--uuid")
    parser.add_argument("--port", type=int, default=30012)
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY)
    parser.add_argument("--source", default="本机 AgentSocket", help="报告中的采集来源说明")
    opts = parser.parse_args()
    try:
        if opts.out.suffix.lower() != ".html" or opts.out.exists():
            raise ValueError("请使用新的 .html 输出文件名")
        with AgentSocket(opts.port, opts.key_file) as client:
            data = capture(client, opts.path, frame=opts.frame, uuid=opts.uuid, trace=opts.trace)
        page = render(data, opts.source)
        with opts.out.open("x", encoding="utf-8") as output:
            output.write(page)
        print(f"{data[0]['path']} · {len(data[1])} 个成员 · {opts.out.resolve()}")
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        sys.exit(str(exc))
