"""
Plant Simulation COM 控制器
管理与 Plant Simulation 的 COM 连接
"""

from typing import Optional, Dict, Any, List


class PlantSimulationController:
    """Plant Simulation COM 控制器"""
    
    def __init__(self):
        self.ps = None
        self.connected = False
        self.model_path: Optional[str] = None
        self.event_controller_path: Optional[str] = None
        self.version: Optional[str] = None
        self.prog_id: Optional[str] = None
    
    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self.connected and self.ps is not None
    
    def get_ps(self):
        """获取 COM 对象，如果未连接则抛出异常"""
        if not self.is_connected():
            raise ConnectionError("未连接到 Plant Simulation")
        return self.ps
    
    def _candidate_prog_ids(self, version: str = "") -> List[str]:
        """
        Build ProgID candidates for old and new documentation variants.

        Plant Simulation 16 docs mention Tecnomatix.PlantSimulationRemoteControl,
        while newer docs/screenshots use Tecnomatix.PlantSimulation.RemoteControl.
        """
        version = (version or "").strip()
        base_ids = [
            "Tecnomatix.PlantSimulation.RemoteControl",
            "Tecnomatix.PlantSimulationRemoteControl",
        ]
        candidates: List[str] = []
        if version:
            for base in base_ids:
                candidates.append(f"{base}.{version}")
            major = version.split(".", 1)[0]
            if major and major != version:
                for base in base_ids:
                    candidates.append(f"{base}.{major}.0")
        candidates.extend(base_ids)
        return list(dict.fromkeys(candidates))

    def connect(self, version: str = "24.4", visible: bool = True) -> Dict[str, Any]:
        """连接到 Plant Simulation"""
        errors = []
        try:
            import win32com.client
            for prog_id in self._candidate_prog_ids(version):
                try:
                    self.ps = win32com.client.Dispatch(prog_id)
                    try:
                        self.ps.SetVisible(visible)
                    except Exception:
                        pass
                    self.connected = True
                    self.version = version
                    self.prog_id = prog_id
                    return {
                        "success": True,
                        "message": f"已连接到 Plant Simulation ({prog_id})",
                        "prog_id": prog_id,
                        "attempted_prog_ids": self._candidate_prog_ids(version),
                    }
                except Exception as e:
                    errors.append(f"{prog_id}: {e}")
                    self.ps = None
                    self.connected = False
            return {"success": False, "error": "无法创建 Plant Simulation COM 对象", "attempts": errors}
        except Exception as e:
            self.connected = False
            return {"success": False, "error": str(e)}
    
    def disconnect(self) -> Dict[str, Any]:
        """断开连接"""
        try:
            self.ps = None
            self.connected = False
            self.model_path = None
            self.event_controller_path = None
            self.version = None
            self.prog_id = None
            return {"success": True, "message": "已断开连接"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def get_value(self, path: str) -> Any:
        """获取属性值"""
        return self.get_ps().GetValue(path)
    
    def set_value(self, path: str, value: Any) -> None:
        """设置属性值"""
        self.get_ps().SetValue(path, value)
    
    def execute_simtalk(self, script: str, *parameters: Any) -> Any:
        """执行 SimTalk 脚本"""
        if parameters:
            return self.get_ps().ExecuteSimTalk(script, *parameters)
        return self.get_ps().ExecuteSimTalk(script)

    def call_com(self, function_name: str, *args: Any) -> Any:
        """Call a documented COM function by name."""
        method = getattr(self.get_ps(), function_name)
        return method(*args)
    
    def get_class_type(self, object_path: str) -> str:
        """
        获取对象的类型名称（版本兼容）
        
        24.x 版本: InternalClassType
        16.x 版本: InternalClassName
        """
        # 先尝试 24.x 的属性名
        try:
            return self.get_value(f"{object_path}.InternalClassType")
        except:
            pass
        
        # 再尝试 16.x 的属性名
        try:
            return self.get_value(f"{object_path}.InternalClassName")
        except:
            pass
        
        return "Unknown"


# 全局控制器实例
_controller: Optional[PlantSimulationController] = None


def get_controller() -> PlantSimulationController:
    """获取或创建控制器实例"""
    global _controller
    if _controller is None:
        _controller = PlantSimulationController()
    return _controller

