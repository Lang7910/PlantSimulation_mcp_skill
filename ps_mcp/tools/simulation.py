"""
仿真控制工具
"""

from typing import Optional
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, ok


def register_tools(mcp: FastMCP):
    """注册仿真控制工具"""
    
    @mcp.tool()
    def start_simulation(event_controller_path: str, without_animation: bool = False) -> dict:
        """
        启动仿真
        
        Args:
            event_controller_path: EventController 的完整路径，如 ".Models.Model.EventController"
            without_animation: 是否无动画运行，COM StartSimulation 的可选参数
        
        Returns:
            操作结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            if controller.get_ps().IsSimulationRunning():
                return {"success": False, "error": "仿真已在运行中"}
            
            try:
                controller.get_ps().StartSimulation(event_controller_path, without_animation)
            except Exception:
                if without_animation:
                    raise
                controller.get_ps().StartSimulation(event_controller_path)
            controller.event_controller_path = event_controller_path
            return ok(message="仿真已启动", event_controller_path=event_controller_path, without_animation=without_animation)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def stop_simulation() -> dict:
        """
        停止正在运行的仿真
        
        Returns:
            操作结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            if not controller.get_ps().IsSimulationRunning():
                return {"success": False, "error": "仿真未在运行"}
            
            controller.get_ps().StopSimulation()
            return ok(message="仿真已停止")
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def reset_simulation(event_controller_path: Optional[str] = None) -> dict:
        """
        重置仿真到初始状态
        
        Args:
            event_controller_path: EventController 路径，为空时使用上次的路径
        
        Returns:
            操作结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        path = event_controller_path or controller.event_controller_path
        if not path:
            return fail("未指定 EventController 路径")
        
        try:
            if controller.get_ps().IsSimulationRunning():
                controller.get_ps().StopSimulation()
            
            controller.get_ps().ResetSimulation(path)
            return ok(message="仿真已重置", event_controller_path=path)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def get_simulation_status() -> dict:
        """
        获取当前仿真状态
        
        Returns:
            包含 running (bool) 和 status ("running"/"stopped") 的状态信息
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            is_running = controller.get_ps().IsSimulationRunning()
            
            # 尝试获取仿真时间
            sim_time = None
            if controller.event_controller_path:
                try:
                    sim_time = controller.get_value(f"{controller.event_controller_path}.SimTime")
                except:
                    pass
            
            return ok(running=is_running, status="running" if is_running else "stopped", sim_time=sim_time, event_controller_path=controller.event_controller_path)
        except Exception as e:
            return fail(str(e))

    @mcp.tool()
    def find_event_controllers() -> dict:
        """
        在模型中递归查找 EventController 对象。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        results = []

        def scan(parent_path: str):
            try:
                num_nodes = controller.get_value(f"{parent_path}.NumNodes") if parent_path else controller.get_value("NumNodes")
            except Exception:
                return
            for index in range(1, num_nodes + 1):
                node_path = f"{parent_path}.node({index})" if parent_path else f"node({index})"
                try:
                    name = controller.get_value(f"{node_path}.Name")
                    class_type = controller.get_class_type(node_path)
                    full_path = f"{parent_path}.{name}" if parent_path else f".{name}"
                    if class_type in ("EventController", "EventCtl"):
                        results.append({"name": name, "path": full_path, "class_type": class_type})
                    if class_type in ("Frame", "Folder", "Network"):
                        scan(full_path)
                except Exception:
                    pass

        scan("")
        return ok(count=len(results), event_controllers=results)
