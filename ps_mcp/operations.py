"""Reviewed wire parameters for MCP. Local CLI flags and transport fields stay private."""

from __future__ import annotations

import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Operation:
    purpose: str
    required: str = ""
    optional: str = ""


BASE = frozenset(["status", "list", "inspect", "get", "cell", "create", "set", "setcell", "connect", "delete"])
SCOPE = "frame frameUuid"
TARGET = "uuid " + SCOPE
PAGE = "offset limit"
TABLE = "expectedWidth expectedHeight " + SCOPE
FRAME = "frame frameUuid uuid "
RUN = "ifState"
CATALOG = {
    "members": "列出成员、签名和权限",
    "attributes": "列出属性及控制引用",
    "methods": "列举方法签名，不执行",
    "controls": "查看控制槽",
    "custom": "列举自定义成员及支持的值",
    "getmany": "按顺序读取指定属性",
    "getall": "读取开放字段的值",
    "distribution": "查询分布定义，不抽样",
}

READ = {
    "status": Operation("在线能力、身份、模式、时钟，通过 ps_status 获取"),
    "list": Operation("列出子对象和连接线", "", "path offset"),
    "inspect": Operation("读取对象概况、UUID 及开放字段", "", "path uuid"),
    "get": Operation("读取单个属性", "path attr", "uuid"),
    "cell": Operation("读取单元格", "path col row", "uuid"),
    "liblist": Operation("列出类库文件夹下的类及子目录，. 表示 Basis", "", "path offset"),
    "framelist": Operation("列出受管 Frame 类内对象", "frame", "path frameUuid uuid offset"),
    "frameinspect": Operation("查询受管 Frame 类内对象", "frame", "path frameUuid uuid"),
    "frameget": Operation("读取类内属性", "frame path attr", "frameUuid uuid"),
    "framecell": Operation("读取类内单元格", "frame path col row", "frameUuid uuid"),
    **{
        op: Operation(
            purpose,
            "path attrs" if op == "getmany" else "path",
            f"{TARGET} {PAGE}" + (" attr" if op == "distribution" else ""),
        )
        for op, purpose in CATALOG.items()
    },
    "inheritance": Operation("追溯生效的继承来源", "path attr", TARGET),
    "health": Operation("控制器状态和请求错误摘要"),
    "errors": Operation("读取请求错误历史，独立仿真故障须另取证", "", "after"),
    "methodinfo": Operation("读取未加密方法的源码、继承信息和 revision", "path", TARGET),
    "methodcheck": Operation("检查当前方法或顶层 source_text 的候选源码，检查返回的 valid", "path", TARGET),
    "controlinfo": Operation("查询控制绑定", "path slot", TARGET),
    "tableinfo": Operation("查看表结构和索引", "path", f"uuid {TABLE} {PAGE}"),
    "tableread": Operation("读取表中矩形区域和摘要", "path col row width height", f"uuid {TABLE}"),
    "simstate": Operation("查看控制器、时钟和状态摘要", "", "uuid ifState"),
    "results": Operation("同一回调内取得多对象统计值", "paths", "targetUuids uuid ifState"),
    "batchcheck": Operation(
        "预检 1 至 16 个 set 或 setcell 步骤，返回前后值和 digest", "steps", SCOPE + " match"
    ),
    "changes": Operation("读取最近受理的写入记录，不含界面编辑", "", "after"),
}

WRITE = {
    "create": Operation("在目标父级创建基础对象，uuid 填父级 UUID", "uuid kind name xyz", "path"),
    "set": Operation("设置属性，先 get 或 inspect，写后回读", "path uuid attr value"),
    "setcell": Operation("设置单元格", "path uuid col row value"),
    "connect": Operation("连接同层物料流对象", "path uuid to toUuid"),
    "delete": Operation("删除指定路径及 UUID 的对象，须明确授权", "path uuid"),
    "addattr": Operation("新增自定义标量属性", "path uuid attr type value"),
    "addmethod": Operation("安装固定模板方法 AS_Remaining", "path uuid attr"),
    "libcreate": Operation("在可用的类库目录下新增文件夹或派生类", "path uuid kind name"),
    "framecreate": Operation("在类内创建基础对象或 Interface", FRAME + "kind name xyz", "path side position"),
    "frameset": Operation("修改类内属性，核对实例继承范围", FRAME + "path attr value"),
    "framesetcell": Operation("修改类表单元格", FRAME + "path col row value"),
    "frameconnect": Operation("连接类内两个对象", FRAME + "path to toUuid"),
    "frameinstantiate": Operation(
        "在类内放置非 Frame 的受管类实例", FRAME + "classPath classUuid name xyz", "path"
    ),
    "instantiate": Operation("在模型内放置受管类实例", "uuid classPath classUuid name xyz", "path"),
    "methodcreate": Operation("在指定父级新建空 Method", "uuid name xyz", "path " + SCOPE),
    "methodset": Operation(
        "更新已核实的方法，顶层 source_text 与 inherit=true 二选一", "path uuid revision", SCOPE + " inherit"
    ),
    "bind": Operation("绑定同层无参 Method", "path uuid slot method methodUuid expected", SCOPE + " revision"),
    "unbind": Operation("解除控制绑定或恢复继承", "path uuid slot expected", SCOPE + " inherit"),
    "tableformat": Operation("定义空表列", "path uuid columns", TABLE),
    "tablewrite": Operation("写入矩形数据", "path uuid col row rows", TABLE + " match"),
    "tableappend": Operation("追加整行数据", "path uuid rows", TABLE + " match"),
    "tableclear": Operation("清除矩形内容", "path uuid col row width height", TABLE + " match"),
    "tableinsert": Operation("插入行或列", "path uuid axis position", TABLE + " column"),
    "tabledelete": Operation("删除行或列", "path uuid axis position", TABLE),
    "simconfig": Operation(
        "调整仿真配置，uuid 填 controllerUuid", "uuid", "end variant realtime scale " + RUN
    ),
    "simstart": Operation("启动或继续，须明确授权", "uuid", RUN),
    "simstop": Operation("暂停运行中的仿真，须明确授权", "uuid", RUN),
    "simreset": Operation("重置时钟和在制品，须明确授权并传 confirmReset=true", "uuid confirmReset", RUN),
    "batch": Operation("执行预检过的步骤，不生成本机恢复日志", "steps match", SCOPE),
    "rollback": Operation("执行已预检的逆向步骤，不自动恢复整个模型", "steps match", SCOPE),
    "portconnect": Operation("连接 Frame 实例的显式接口", "path uuid to toUuid unitUuid"),
}

NOTES = {
    "path": "相对于根或指定 Frame 类的路径，省略时默认为 .。liblist/libcreate 用类库绝对路径",
    "uuid": "操作对象 UUID，创建填父级、连接填起点、仿真控制填 controllerUuid",
    "frame": "受管 Frame 类绝对路径，写入须同时提供 frameUuid",
    "xyz": "三维坐标 [x,y,z]，米",
    "row": "行号从 1 开始，表格范围操作也可传已有文字索引",
    "col": "列号从 1 开始，表格范围操作也可传已有文字索引",
    "rows": "二维 JSON 数组，按行排列",
    "columns": "列定义数组，每项含 name、type",
    "axis": "row 或 column",
    "slot": "EntranceCtrl 或 ExitCtrl",
    "expected": "现有控制绑定的方法 UUID，未绑定填 none",
    "revision": "methodinfo 返回的旧版本",
    "steps": "JSON 数组，每项指定 op、path、value，set 需 attr，setcell 需 col 和 row，提交需逐项 uuid",
    "match": "对应 batchcheck 或 tableread 返回的 digest",
    "attrs": "1 至 50 个属性名的 JSON 数组",
    "paths": "1 至 32 个对象路径的 JSON 数组",
    "after": "从 0 开始，续查用上一页 latest",
    "offset": "从 0 开始，续查用上一页 next",
}


def describe(operation: str = "", *, read_only: bool = False) -> dict:
    if not operation:
        return {
            "ok": True,
            "queries": sorted(READ),
            "edits": [] if read_only else sorted(WRITE),
            "note": "客户端命令目录。先用 ps_status 核对在线实例、extensions 和菜单权限。",
        }
    definition = READ.get(operation) or (None if read_only else WRITE.get(operation))
    if not definition:
        return {"ok": False, "error": "unsupported_operation"}
    required, optional = definition.required.split(), definition.optional.split()
    tool = "ps_status" if operation == "status" else "ps_edit" if operation in WRITE else "ps_query"
    return {
        "ok": True,
        "tool": tool,
        "purpose": definition.purpose,
        "required": required,
        "optional": optional,
        "notes": {k: NOTES[k] for k in required + optional if k in NOTES},
        "requiresExtension": operation not in BASE,
    }


def parameters(operation: str, params: dict | None, *, edit: bool, source_text: str | None) -> dict:
    """Reject transport overrides, unknown arguments and incomplete writes before connecting."""
    definition = (WRITE if edit else READ).get(operation)
    if definition is None:
        raise ValueError("命令未开放或读写通道不符，请用 ps_help 查询")
    if params is not None and not isinstance(params, dict):
        raise ValueError("params 必须是 JSON 对象")
    p = {} if params is None else params.copy()
    required = set(definition.required.split())
    optional = set(definition.optional.split())
    if p.keys() - required - optional or required - p.keys():
        raise ValueError("缺少必需参数或包含未开放参数，请用 ps_help 查询")
    if "path" in optional:
        p.setdefault("path", ".")
    if ("frameUuid" in p and "frame" not in p) or (edit and "frame" in p and "frameUuid" not in p):
        raise ValueError("请核对 frame 和 frameUuid")
    for key in (
        "uuid",
        "toUuid",
        "unitUuid",
        "classUuid",
        "frameUuid",
        "methodUuid",
        "path",
        "frame",
        "attr",
        "name",
        "match",
        "revision",
    ):
        if key in p and (not isinstance(p[key], str) or not p[key].strip()):
            raise ValueError(f"{key} 需要非空字符串")
    if source_text is not None and operation not in ("methodcheck", "methodset"):
        raise ValueError("只有 methodcheck 和 methodset 接受顶层 source_text")
    if source_text is not None:
        text = source_text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
        if "\x00" in text or len(text) > 48000:
            raise ValueError("源码不能含 NUL 或超过 48000 字符")
        text.encode()
    if operation == "methodset" and (source_text is not None) == (p.get("inherit") is True):
        raise ValueError("请提供 source_text 或 inherit=true，二选一")
    if "inherit" in p and p["inherit"] is not True:
        raise ValueError("恢复继承需要 inherit=true，否则请省略")
    if operation == "simreset" and p["confirmReset"] is not True:
        raise ValueError("重置会清空在制品，须明确授权并传 confirmReset=true")
    if "steps" in p:
        steps = p["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 16:
            raise ValueError("每次预检或提交 1 至 16 步")
        for step in steps:
            if not isinstance(step, dict) or step.get("op") not in ("set", "setcell"):
                raise ValueError("批次仅支持 set 和 setcell")
            fields = {"op", "path", "value"}
            cell = step["op"] == "setcell"
            fields.update({"col", "row"} if cell else {"attr"})
            checks = {"expect", "expectInherited", "expectType"}
            if cell:
                checks.add("expectShape")
            if operation == "rollback":
                fields.update(checks)
            if not fields <= step.keys() or step.keys() - fields - checks - {"uuid", "inherit"}:
                raise ValueError("请核对批次内各步骤的字段和原值条件")
            if edit and (not isinstance(step.get("uuid"), str) or not step["uuid"].strip()):
                raise ValueError("提交时每步必须携带对象 UUID")
    json.dumps(p, allow_nan=False)
    return p
