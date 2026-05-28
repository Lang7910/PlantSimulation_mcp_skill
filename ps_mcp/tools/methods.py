"""
Method 代码管理工具

注意: 访问 Method 对象的属性需要在路径前加 & 符号
例如: &.Models.Model.MyMethod.Program
"""

from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, method_path_to_ref, ok, parse_json_or_csv, parse_value, simtalk_literal


def register_tools(mcp: FastMCP):
    """注册 Method 代码管理工具"""
    
    @mcp.tool()
    def get_method_code(method_path: str) -> dict:
        """
        获取 Method 对象的 SimTalk 代码
        
        Args:
            method_path: Method 对象的完整路径，如 ".Models.Model.Init"
        
        Returns:
            Method 的 SimTalk 源代码
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            # 使用 & 前缀访问 Method 属性
            method_ref = method_path_to_ref(method_path)
            
            # 获取 Program 属性
            code = controller.get_value(f"{method_ref}.Program")
            
            return ok(method_path=method_path, method_ref=method_ref, code=code)
            
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def set_method_code(method_path: str, code: str) -> dict:
        """
        设置 Method 对象的 SimTalk 代码
        
        Args:
            method_path: Method 对象的完整路径
            code: 新的 SimTalk 代码
        
        Returns:
            设置结果
        
        Warning:
            此操作会覆盖原有代码，请谨慎使用
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            # 使用 & 前缀访问 Method 属性
            method_ref = method_path_to_ref(method_path)
            
            # 设置 Program 属性
            controller.set_value(f"{method_ref}.Program", code)
            
            return ok(method_path=method_path, method_ref=method_ref, message="Method 代码已更新")
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def execute_method(method_path: str, parameters: str = "") -> dict:
        """
        执行指定的 Method
        
        Args:
            method_path: Method 对象的完整路径
            parameters: 可选，JSON 数组或逗号分隔参数，会作为 Method.execute(...) 参数传入
        
        Returns:
            执行结果
        
        Warning:
            COM 接口无法检测 Method 内部的运行时错误或语法错误。
            "success: true" 只表示执行命令已发送，不保证代码正确执行。
            如果 Method 代码有错误，Plant Simulation 会弹出错误对话框。
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            # 执行方法也需要 & 前缀
            method_ref = method_path_to_ref(method_path)
            args = [simtalk_literal(parse_value(arg)) for arg in parse_json_or_csv(parameters)]
            command = f"{method_ref}.execute({', '.join(args)})" if args else f"{method_ref}.execute"
            result = controller.execute_simtalk(command)
            return ok(
                method_path=method_path,
                method_ref=method_ref,
                command=command,
                result=result,
                message="执行命令已发送（注意：COM 通常无法检测 Method 内部错误，请在 PS 中确认执行结果）",
            )
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def get_method_info(method_path: str) -> dict:
        """
        获取 Method 对象的基本信息
        
        Args:
            method_path: Method 对象的完整路径
        
        Returns:
            Method 的属性信息（类型、名称等）
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            method_ref = method_path_to_ref(method_path)
            
            info = {
                "path": method_path,
                "name": controller.get_value(f"{method_ref}.Name"),
                "class_type": controller.get_class_type(method_ref),
            }
            
            return ok(info=info)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def create_method(frame_path: str, method_name: str = "", 
                      code: str = "", x_pos: int = 0, y_pos: int = 0) -> dict:
        """
        创建一个新的 Method 对象
        
        Args:
            frame_path: 目标 Frame 路径，如 ".Models.Model"
            method_name: Method 名称，为空则自动命名
            code: SimTalk 代码，为空则创建空方法
            x_pos: X 坐标位置
            y_pos: Y 坐标位置
        
        Returns:
            创建结果，包含 path 和 name
        
        Example:
            create_method(".Models.Model", "MyMethod", "print \"Hello\"", 100, 50)
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            # 使用 createObject 创建 Method（Method 类也需要 & 前缀）
            controller.execute_simtalk(
                f'.InformationFlow.&Method.createObject({frame_path}, {x_pos}, {y_pos})'
            )
            
            # 获取新创建的 Method
            num_nodes = controller.get_value(f"{frame_path}.NumNodes")
            last_node = f"{frame_path}.node({num_nodes})"
            created_name = controller.get_value(f"{last_node}.Name")
            created_path = f"{frame_path}.{created_name}"
            
            # 如果指定了名称，重命名
            if method_name and method_name != created_name:
                try:
                    method_ref = method_path_to_ref(created_path)
                    controller.set_value(f"{method_ref}.Name", method_name)
                    created_name = method_name
                    created_path = f"{frame_path}.{method_name}"
                except:
                    pass
            
            # 如果提供了代码，设置代码
            if code:
                method_ref = method_path_to_ref(created_path)
                controller.set_value(f"{method_ref}.Program", code)
            
            return ok(path=created_path, name=created_name, message=f"成功创建 Method: {created_name}")
        except Exception as e:
            return fail(str(e))

