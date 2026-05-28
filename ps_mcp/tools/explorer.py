"""
项目树浏览工具

注意: 只有 Frame (Network) 和 Folder 对象有 NumNodes 属性
普通对象如 Station, Source 等没有 NumNodes
"""

from typing import Dict, List, Any
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller


# 可以包含子对象的类型 (有 NumNodes 属性)
CONTAINER_TYPES = ["Network", "Folder", "Frame"]


def register_tools(mcp: FastMCP):
    """注册项目浏览工具"""
    
    @mcp.tool()
    def list_frames() -> dict:
        """
        列出模型中所有的 Frame (Network) 对象
        
        Frame 是 Plant Simulation 中的主要容器，包含仿真模型的组件
        
        Returns:
            包含所有 Frame 的列表，每个 Frame 有 name 和 path 属性
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        frames = {}
        
        def scan_recursive(parent_path: str, depth: int = 0):
            try:
                num_nodes = controller.get_value(f"{parent_path}.NumNodes")
                for i in range(1, num_nodes + 1):
                    node_path = f"{parent_path}.node({i})"
                    try:
                        class_name = controller.get_class_type(node_path)
                        obj_name = controller.get_value(f"{node_path}.Name")
                        full_path = f"{parent_path}.{obj_name}"
                        
                        if class_name == "Frame":
                            display_name = full_path.lstrip(".")
                            frames[display_name] = full_path
                            scan_recursive(full_path, depth + 1)
                        elif class_name in CONTAINER_TYPES:
                            # 只有容器类型才继续递归
                            scan_recursive(full_path, depth + 1)
                    except:
                        pass
            except:
                pass
        
        try:
            # 扫描根节点
            try:
                num_root = controller.get_value("NumNodes")
                for i in range(1, num_root + 1):
                    node_path = f"node({i})"
                    try:
                        class_name = controller.get_class_type(node_path)
                        obj_name = controller.get_value(f"{node_path}.Name")
                        
                        if obj_name == "Basis":
                            continue
                        
                        full_path = f".{obj_name}"
                        if class_name == "Frame":
                            frames[obj_name] = full_path
                        
                        # 只有容器类型才递归
                        if class_name in CONTAINER_TYPES:
                            scan_recursive(full_path, 1)
                    except:
                        pass
            except:
                pass
            
            return {
                "success": True,
                "count": len(frames),
                "frames": [{"name": n, "path": p} for n, p in frames.items()]
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @mcp.tool()
    def list_objects(frame_path: str) -> dict:
        """
        列出指定 Frame 内的所有对象
        
        Args:
            frame_path: Frame 的完整路径，如 ".Models.Model"
        
        Returns:
            对象列表，包含每个对象的 name、path 和 class (类型)
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        objects = []
        try:
            num_nodes = controller.get_value(f"{frame_path}.NumNodes")
            
            for i in range(1, num_nodes + 1):
                node_path = f"{frame_path}.node({i})"
                try:
                    obj_name = controller.get_value(f"{node_path}.Name")
                    class_name = controller.get_class_type(node_path)
                    full_path = f"{frame_path}.{obj_name}"
                    
                    objects.append({
                        "name": obj_name,
                        "path": full_path,
                        "class": class_name
                    })
                except:
                    pass
            
            return {
                "success": True,
                "frame": frame_path,
                "count": len(objects),
                "objects": objects
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @mcp.tool()
    def list_all_objects() -> dict:
        """
        列出项目树中的所有对象（递归）
        
        只在 Frame/Folder 中递归，普通对象不会尝试获取 NumNodes
        
        Returns:
            包含所有对象的列表，每个对象有 name、path、class 和 depth 属性
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        all_objects: List[Dict[str, Any]] = []
        
        def scan_container(parent_path: str, depth: int = 0):
            """扫描容器内的对象"""
            try:
                num_nodes = controller.get_value(f"{parent_path}.NumNodes") if parent_path else controller.get_value("NumNodes")
                
                for i in range(1, num_nodes + 1):
                    node_path = f"{parent_path}.node({i})" if parent_path else f"node({i})"
                    try:
                        obj_name = controller.get_value(f"{node_path}.Name")
                        class_name = controller.get_class_type(node_path)
                        
                        if obj_name == "Basis":
                            continue
                        
                        full_path = f"{parent_path}.{obj_name}" if parent_path else f".{obj_name}"
                        
                        all_objects.append({
                            "name": obj_name,
                            "path": full_path,
                            "class": class_name,
                            "depth": depth
                        })
                        
                        # 只有容器类型才递归（基于类名判断，避免尝试读取 NumNodes）
                        if class_name in CONTAINER_TYPES:
                            scan_container(full_path, depth + 1)
                    except:
                        pass
            except:
                pass
        
        try:
            scan_container("")
            return {
                "success": True,
                "count": len(all_objects),
                "objects": all_objects
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

