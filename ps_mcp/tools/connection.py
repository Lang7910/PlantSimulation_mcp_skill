"""
连接和模型管理工具
"""

import os
from typing import Dict, Any
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, ok, parse_value


COM_FUNCTIONS = {
    "SetVisible",
    "SetNoMessageBox",
    "SetTrustModels",
    "SetSuppressStartOf3D",
    "SetLicenseType",
    "OpenConsoleLogFile",
    "QuitAfterTime",
    "SetPathContext",
}


def register_tools(mcp: FastMCP):
    """注册连接管理工具"""
    
    @mcp.tool()
    def connect_plant_simulation(version: str = "24.4", visible: bool = True) -> dict:
        """
        连接到 Plant Simulation 应用程序
        
        Args:
            version: Plant Simulation 版本号，如 "24.4"、"16.0" 等
            visible: 是否显示 Plant Simulation 窗口
        
        Returns:
            连接结果，包含 success 状态和消息
        """
        controller = get_controller()
        return controller.connect(version, visible)
    
    @mcp.tool()
    def disconnect() -> dict:
        """
        断开与 Plant Simulation 的连接
        
        Returns:
            断开结果
        """
        controller = get_controller()
        return controller.disconnect()
    
    @mcp.tool()
    def load_model(model_path: str) -> dict:
        """
        加载 Plant Simulation 模型文件 (.spp)
        
        Args:
            model_path: 模型文件的完整路径，如 "D:/Models/demo.spp"
        
        Returns:
            加载结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            model_path = os.path.normpath(model_path)
            if not os.path.exists(model_path):
                return {"success": False, "error": f"文件不存在: {model_path}"}
            
            controller.get_ps().LoadModel(model_path)
            controller.model_path = model_path
            return {"success": True, "message": f"已加载模型: {model_path}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @mcp.tool()
    def new_model(model_path: str = "") -> dict:
        """
        创建一个新的 Plant Simulation 模型。

        Args:
            model_path: 新模型文件路径，如 "D:/Models/new_model.spp"；为空时调用无参数 NewModel

        Returns:
            创建结果
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        try:
            if model_path:
                model_path = os.path.normpath(model_path)
                controller.get_ps().NewModel(model_path)
                controller.model_path = model_path
            else:
                controller.get_ps().NewModel()
                controller.model_path = None
            return ok(message=f"已创建新模型: {model_path or '(untitled)'}", model_path=model_path or None)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def save_model(model_path: str = "") -> dict:
        """
        保存当前模型
        
        Args:
            model_path: 保存路径，为空则保存到原路径
        
        Returns:
            保存结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            save_path = model_path or controller.model_path
            if not save_path:
                return {"success": False, "error": "未指定保存路径"}
            
            controller.get_ps().SaveModel(save_path)
            return {"success": True, "message": f"已保存模型: {save_path}"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @mcp.tool()
    def get_connection_status() -> dict:
        """
        获取当前连接状态
        
        Returns:
            连接状态信息
        """
        controller = get_controller()
        return {
            "success": True,
            "connected": controller.is_connected(),
            "model_path": controller.model_path,
            "event_controller_path": controller.event_controller_path,
            "version": controller.version,
            "prog_id": controller.prog_id,
        }
    
    @mcp.tool()
    def close_model() -> dict:
        """
        关闭当前活动模型
        
        这对应于 Plant Simulation 的"关闭模型"命令。
        关闭模型后可以加载新模型。
        
        Returns:
            关闭结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            controller.get_ps().CloseModel()
            controller.model_path = None
            return {"success": True, "message": "模型已关闭"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    @mcp.tool()
    def set_path_context(path_context: str) -> dict:
        """
        设置 COM 相对路径上下文。

        设置后 GetValue/SetValue/ExecuteSimTalk 中的相对路径会以该路径为起点。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        try:
            controller.get_ps().SetPathContext(path_context)
            return ok(path_context=path_context, message="路径上下文已设置")
        except Exception as e:
            return fail(str(e))

    @mcp.tool()
    def configure_remote_control(
        visible: bool = True,
        no_message_box: bool = True,
        trust_models: bool = False,
        suppress_start_of_3d: bool = False,
        console_log_file: str = "",
    ) -> dict:
        """
        配置常用 COM 运行选项，便于无人值守创建/加载/运行模型。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        applied = {}
        errors = {}
        calls = [
            ("SetVisible", visible),
            ("SetNoMessageBox", no_message_box),
            ("SetTrustModels", trust_models),
            ("SetSuppressStartOf3D", suppress_start_of_3d),
        ]
        if console_log_file:
            calls.append(("OpenConsoleLogFile", os.path.normpath(console_log_file)))

        for function_name, value in calls:
            try:
                controller.call_com(function_name, value)
                applied[function_name] = value
            except Exception as e:
                errors[function_name] = str(e)

        return ok(applied=applied, errors=errors or None)

    @mcp.tool()
    def call_remote_control(function_name: str, arg1: str = "", arg2: str = "", arg3: str = "") -> dict:
        """
        调用白名单内的 Plant Simulation COM 函数。

        支持 SetVisible、SetNoMessageBox、SetTrustModels、SetSuppressStartOf3D、
        SetLicenseType、OpenConsoleLogFile、QuitAfterTime、SetPathContext。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        if function_name not in COM_FUNCTIONS:
            return fail(f"不允许调用该 COM 函数: {function_name}", allowed=sorted(COM_FUNCTIONS))

        args = [parse_value(arg) for arg in (arg1, arg2, arg3) if arg != ""]
        try:
            result = controller.call_com(function_name, *args)
            return ok(function=function_name, args=args, result=result)
        except Exception as e:
            return fail(str(e), function=function_name, args=args)
