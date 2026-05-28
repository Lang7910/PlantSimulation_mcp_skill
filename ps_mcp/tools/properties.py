"""
属性读写工具
"""

from typing import Optional
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, ok, parse_assignments, parse_json_or_csv, parse_value, unique_items


# 按类型定义的属性列表
TYPE_ATTRIBUTES = {
    "Source": ["Interval", "Amount", "MUClass", "NumMU", "StatNumOut", "StatNumIn"],
    "NwSource": ["Interval", "Amount", "MUClass", "NumMU", "StatNumOut", "StatNumIn"],
    "Drain": ["Capacity", "NumMU", "ProcTime", "StatNumIn", "StatNumOut"],
    "Place": ["Capacity", "ProcTime", "SetupTime", "NumMU", "MTTR", "MTBF", "StatNumIn", "StatNumOut"],
    "EventController": ["SimTime", "End", "Speed", "RealtimeScale", "Realtime"],
    "EventCtl": ["SimTime", "End", "Speed", "RealtimeScale", "Realtime"],
    "Buffer": ["Capacity", "NumMU", "StatNumIn", "StatNumOut"],
    "SingleProc": ["Capacity", "ProcTime", "SetupTime", "NumMU", "StatNumIn", "StatNumOut"],
    "Station": ["Capacity", "ProcTime", "SetupTime", "NumMU", "StatNumIn", "StatNumOut"],
    "DataTable": ["XDim", "YDim", "ColumnIndex", "RowIndex"],
    "DataList": ["XDim", "ColumnIndex"],
}

COMMON_ATTRIBUTES = ["Name", "InternalClassType", "InternalClassName", "Class", "XPos", "YPos", "Label"]

ATTRIBUTE_ALIASES = {
    "class_type": ["InternalClassType", "InternalClassName"],
    "position_x": ["XPos", "XDim"],
    "position_y": ["YPos", "YDim"],
    "processing_time": ["ProcTime", "ProcessingTime", "CycleTime"],
    "setup_time": ["SetupTime"],
    "capacity": ["Capacity"],
    "mu_class": ["MUClass"],
    "interval": ["Interval"],
    "amount": ["Amount"],
}


def register_tools(mcp: FastMCP):
    """注册属性读写工具"""
    
    @mcp.tool()
    def get_value(path: str) -> dict:
        """
        获取任意属性或对象的值
        
        Args:
            path: 属性的完整路径，如 ".Models.Model.Source.Interval"
        
        Returns:
            属性值
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            value = controller.get_value(path)
            return ok(path=path, value=value)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def set_value(path: str, value: str) -> dict:
        """
        设置属性值
        
        Args:
            path: 属性的完整路径
            value: 要设置的值 (会自动尝试转换类型)
        
        Returns:
            操作结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        # 尝试转换值类型
        converted = parse_value(value)
        
        try:
            controller.set_value(path, converted)
            return ok(path=path, value=converted, message="属性已更新")
        except Exception as e:
            return fail(str(e))

    @mcp.tool()
    def get_values(paths: str) -> dict:
        """
        批量读取多个属性。

        Args:
            paths: JSON 数组或逗号分隔路径列表
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        result = {}
        errors = {}
        for path in parse_json_or_csv(paths):
            try:
                result[path] = controller.get_value(path)
            except Exception as e:
                errors[path] = str(e)
        return ok(values=result, errors=errors or None)

    @mcp.tool()
    def set_values(assignments: str) -> dict:
        """
        批量设置属性。

        Args:
            assignments: JSON 对象或 "path=value,path=value"
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        updated = {}
        errors = {}
        for path, value in parse_assignments(assignments):
            try:
                controller.set_value(path, value)
                updated[path] = value
            except Exception as e:
                errors[path] = str(e)
        return ok(updated=updated, errors=errors or None)
    
    @mcp.tool()
    def get_object_properties(object_path: str, properties: Optional[str] = None) -> dict:
        """
        获取对象的多个属性值
        
        Args:
            object_path: 对象的完整路径
            properties: 要查询的属性名，逗号分隔。为空时使用默认属性
        
        Returns:
            属性值字典
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        # 解析属性列表
        if properties:
            prop_list = parse_json_or_csv(properties)
        else:
            # 根据类型获取默认属性
            try:
                class_name = controller.get_class_type(object_path)
                specific = TYPE_ATTRIBUTES.get(class_name, [])
                prop_list = unique_items(COMMON_ATTRIBUTES + specific)
            except:
                prop_list = COMMON_ATTRIBUTES
        
        result = {}
        errors = []
        
        for prop in prop_list:
            try:
                value = controller.get_value(f"{object_path}.{prop}")
                result[prop] = value
            except Exception as e:
                errors.append(f"{prop}: {str(e)}")
        
        return {
            "success": True,
            "object_path": object_path,
            "properties": result,
            "errors": errors if errors else None
        }

    @mcp.tool()
    def get_object_info(object_path: str) -> dict:
        """
        获取对象基础信息，自动兼容 InternalClassType / InternalClassName。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        try:
            info = {
                "path": object_path,
                "name": None,
                "class_type": controller.get_class_type(object_path),
                "properties": {},
            }
            for prop in COMMON_ATTRIBUTES:
                try:
                    info["properties"][prop] = controller.get_value(f"{object_path}.{prop}")
                except Exception:
                    pass
            info["name"] = info["properties"].get("Name")
            return ok(info=info)
        except Exception as e:
            return fail(str(e))

    @mcp.tool()
    def resolve_attribute(object_path: str, logical_name: str) -> dict:
        """
        根据逻辑属性名尝试多个版本/对象属性名，返回第一个可读取的属性。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        candidates = ATTRIBUTE_ALIASES.get(logical_name, [logical_name])
        errors = {}
        for attr in candidates:
            path = f"{object_path}.{attr}"
            try:
                return ok(path=path, attribute=attr, value=controller.get_value(path), candidates=candidates)
            except Exception as e:
                errors[attr] = str(e)
        return fail(f"没有可用属性: {logical_name}", candidates=candidates, errors=errors)
    
    @mcp.tool()
    def execute_simtalk(script: str, parameter1: Optional[str] = None, parameter2: Optional[str] = None, parameter3: Optional[str] = None) -> dict:
        """
        执行 SimTalk 脚本代码
        
        Args:
            script: 要执行的 SimTalk 代码
            parameter1: 可选参数 1
            parameter2: 可选参数 2
            parameter3: 可选参数 3
        
        Returns:
            执行结果
        
        Example:
            execute_simtalk("print .Models.Model.Source.Name")
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            params = [parse_value(p) for p in (parameter1, parameter2, parameter3) if p is not None]
            result = controller.execute_simtalk(script, *params)
            return ok(result=result, parameters=params)
        except Exception as e:
            return fail(str(e))
