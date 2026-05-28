"""
对象管理工具 - 创建、删除、移动对象
"""

from typing import Dict, Any, Optional
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, join_path, ok, parse_assignments, simtalk_literal


# 常用类库路径
CLASS_LIBRARY = {
    # 物流对象 (MaterialFlow)
    "Station": ".MaterialFlow.Station",
    "SingleProc": ".MaterialFlow.SingleProc",
    "ParallelProc": ".MaterialFlow.ParallelProc",
    "Assembly": ".MaterialFlow.Assembly",
    "DismantleStation": ".MaterialFlow.DismantleStation",
    "Buffer": ".MaterialFlow.Buffer",
    "Sorter": ".MaterialFlow.Sorter",
    "Source": ".MaterialFlow.Source",
    "Drain": ".MaterialFlow.Drain",
    "Turntable": ".MaterialFlow.Turntable",
    "FlowControl": ".MaterialFlow.FlowControl",
    "Connector": ".MaterialFlow.Connector",
    "Line": ".MaterialFlow.Line",
    "Track": ".MaterialFlow.Track",
    "TwoLaneTrack": ".MaterialFlow.TwoLaneTrack",
    "Conveyor": ".MaterialFlow.Conveyor",
    "Turnplate": ".MaterialFlow.Turnplate",
    "TransferStation": ".MaterialFlow.TransferStation",
    "Store": ".MaterialFlow.Store",
    "Frame": ".MaterialFlow.Frame",  # Frame 也在 MaterialFlow 中
    "EventController": ".MaterialFlow.EventController",
    
    # 信息流对象 (InformationFlow)
    "Method": ".InformationFlow.&Method",
    "Variable": ".InformationFlow.&Variable",
    "DataTable": ".InformationFlow.DataTable",
    "DataList": ".InformationFlow.DataList",
    "DataStack": ".InformationFlow.DataStack",
    "DataQueue": ".InformationFlow.DataQueue",
    "TableFile": ".InformationFlow.DataTable",
    "Generator": ".InformationFlow.Generator",
    "Trigger": ".InformationFlow.Trigger",
    "AttributeExplorer": ".InformationFlow.AttributeExplorer",
    "Chart": ".InformationFlow.Chart",
    "Display": ".InformationFlow.Display",
    
    # 用户界面对象 (UserInterface)
    "Comment": ".UserInterface.Comment",
    "Button": ".UserInterface.Button",
    "Checkbox": ".UserInterface.Checkbox",
    "DropDownList": ".UserInterface.DropDownList",

    # 移动单元和资源
    "Entity": ".MUs.Entity",
    "Container": ".MUs.Container",
    "Transporter": ".MUs.Transporter",
    "Worker": ".Resources.Worker",
    "WorkerPool": ".Resources.WorkerPool",
    "Broker": ".Resources.Broker",
    "Exporter": ".Resources.Exporter",
    "Importer": ".Resources.Importer",
}


def register_tools(mcp: FastMCP):
    """注册对象管理工具"""
    
    @mcp.tool()
    def get_class_library(library_path: str = ".MaterialFlow") -> dict:
        """
        动态扫描类库文件夹，获取可用的对象类型
        
        Args:
            library_path: 类库路径，如 ".MaterialFlow", ".InformationFlow", ".Fluids"
                         常用类库:
                         - .MaterialFlow (物流对象: Station, Source, Drain...)
                         - .InformationFlow (信息流: Method, Variable, TableFile...)
                         - .Fluids (流体对象: Pipe, Tank, Mixer...)
                         - .Resources (资源对象: Worker, Transporter...)
                         - .MUs (移动单元: Entity, Container...)
        
        Returns:
            类型字典，包含该类库下所有可用对象类型
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            classes = {}
            
            # 扫描类库文件夹
            try:
                num_nodes = controller.get_value(f"{library_path}.NumNodes")
                for i in range(1, num_nodes + 1):
                    node_path = f"{library_path}.node({i})"
                    try:
                        obj_name = controller.get_value(f"{node_path}.Name")
                        full_path = f"{library_path}.{obj_name}"
                        classes[obj_name] = full_path
                    except:
                        pass
            except:
                pass
            
            return ok(library=library_path, count=len(classes), classes=classes)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def create_object(
        frame_path: str,
        class_type: str,
        object_name: str = "",
        x_pos: int = 0,
        y_pos: int = 0,
        attributes: str = "",
    ) -> dict:
        """
        在指定 Frame 中创建一个新对象
        
        Args:
            frame_path: 目标 Frame 的完整路径，如 ".Models.Model"
            class_type: 对象类型名称（如 "Station"）或完整类路径
            object_name: 新对象名称，为空则使用 PS 自动命名
            x_pos: X 坐标位置
            y_pos: Y 坐标位置
            attributes: 创建后设置的属性，JSON 对象或 "Attr=Value,Other=Value"
        
        Returns:
            创建结果，包含新对象的 path、name、class
        
        Example:
            create_object(".Models.Model", "Station", "MyStation", 100, 50)
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            # 检查 Frame 是否存在
            try:
                controller.get_value(f"{frame_path}.Name")
            except:
                return fail(f"Frame 不存在: {frame_path}")
            
            # 转换类型名为完整路径
            class_path = CLASS_LIBRARY.get(class_type, class_type)
            
            # 检查类是否存在
            try:
                controller.get_value(f"{class_path}.Name")
            except:
                return fail(f"类不存在: {class_path}")
            
            # 创建对象 - SimTalk: class.createObject(frame, x, y)
            controller.execute_simtalk(f'{class_path}.createObject({frame_path}, {x_pos}, {y_pos})')
            
            # 获取新创建的对象信息
            num_nodes = controller.get_value(f"{frame_path}.NumNodes")
            last_node = f"{frame_path}.node({num_nodes})"
            created_name = controller.get_value(f"{last_node}.Name")
            created_class = controller.get_class_type(last_node)
            created_path = f"{frame_path}.{created_name}"
            
            # 如果指定了名称，尝试重命名
            if object_name and object_name != created_name:
                try:
                    controller.set_value(f"{created_path}.Name", object_name)
                    created_name = object_name
                    created_path = join_path(frame_path, object_name)
                except:
                    pass

            set_errors = {}
            for attr, value in parse_assignments(attributes):
                try:
                    controller.set_value(f"{created_path}.{attr}", value)
                except Exception as e:
                    set_errors[attr] = str(e)
            
            return ok(
                path=created_path,
                name=created_name,
                class_type=created_class,
                class_path=class_path,
                attribute_errors=set_errors or None,
                message=f"成功创建对象 {created_name}",
            )
        except Exception as e:
            return fail(str(e))

    @mcp.tool()
    def derive_class(class_path: str, destination_path: str = "", class_name: str = "") -> dict:
        """
        从类库对象派生新类。

        Args:
            class_path: 源类路径，如 ".MaterialFlow.Station" 或 "Station"
            destination_path: 目标类库文件夹，为空时使用源类所在文件夹
            class_name: 新类名，为空则使用 Plant Simulation 自动命名
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        source_path = CLASS_LIBRARY.get(class_path, class_path)
        args = []
        if destination_path:
            args.append(destination_path)
        if class_name:
            args.append(simtalk_literal(class_name))
        script = f"{source_path}.derive({', '.join(args)})" if args else f"{source_path}.derive"
        try:
            result = controller.execute_simtalk(script)
            return ok(source=source_path, destination=destination_path or None, name=class_name or None, result=str(result))
        except Exception as e:
            return fail(str(e), script=script)
    
    @mcp.tool()
    def delete_object(object_path: str) -> dict:
        """
        删除指定的对象
        
        Args:
            object_path: 要删除的对象路径，如 ".Models.Model.Station"
        
        Returns:
            删除结果
        
        Warning:
            此操作不可撤销，请谨慎使用
        
        Note:
            Method 对象会自动添加 & 前缀处理
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            # 检测对象类型，Method 需要特殊处理
            try:
                # 先尝试普通方式获取类型
                class_type = controller.get_class_type(object_path)
            except:
                class_type = "Unknown"

            if class_type == "Unknown":
                # 可能是 Method，尝试用 & 前缀
                last_dot = object_path.rfind(".")
                if last_dot >= 0:
                    parent = object_path[:last_dot + 1]
                    name = object_path[last_dot + 1:]
                    method_ref = f"{parent}&{name}"
                    try:
                        class_type = controller.get_class_type(method_ref)
                    except:
                        return {"success": False, "error": f"对象不存在: {object_path}"}
                else:
                    return {"success": False, "error": f"对象不存在: {object_path}"}
            
            # 构建删除路径
            if class_type == "Method":
                # Method 需要 & 前缀
                last_dot = object_path.rfind(".")
                if last_dot >= 0:
                    parent = object_path[:last_dot + 1]
                    name = object_path[last_dot + 1:]
                    delete_path = f"{parent}&{name}"
                else:
                    delete_path = f"&{object_path}"
            else:
                delete_path = object_path
            
            # Execute through an object variable. This avoids parsing ".Frame.&Method.deleteObject"
            # as a Method execution result followed by deleteObject in newer versions.
            if class_type == "Method":
                script = f"""
-> boolean
var obj: object := {delete_path}
if obj = void
    return false
end
return obj.deleteObject
"""
            else:
                script = f"-> boolean; return {delete_path}.deleteObject"

            result = controller.execute_simtalk(script)
            if result is False:
                return fail(f"删除失败，Plant Simulation 返回 false: {object_path}", object_path=object_path, delete_path=delete_path)
            
            # 删除成功
            return ok(message=f"成功删除对象 {object_path}", result=result, delete_path=delete_path)
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def move_object(object_path: str, x_pos: int, y_pos: int) -> dict:
        """
        移动对象到新位置
        
        Args:
            object_path: 对象路径
            x_pos: 新的 X 坐标
            y_pos: 新的 Y 坐标
        
        Returns:
            移动结果
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            controller.set_value(f"{object_path}.XPos", x_pos)
            controller.set_value(f"{object_path}.YPos", y_pos)
            return ok(message=f"已移动对象到 ({x_pos}, {y_pos})")
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def rename_object(object_path: str, new_name: str) -> dict:
        """
        重命名对象
        
        Args:
            object_path: 对象路径
            new_name: 新名称
        
        Returns:
            重命名结果，包含新路径
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            controller.set_value(f"{object_path}.Name", new_name)
            
            # 计算新路径
            parent_path = ".".join(object_path.split(".")[:-1])
            new_path = f"{parent_path}.{new_name}"
            
            return ok(old_path=object_path, new_path=new_path, message=f"已重命名为 {new_name}")
        except Exception as e:
            return fail(str(e))
    
    @mcp.tool()
    def connect_objects(
        from_object: str,
        to_object: str,
        connector_class: str = ".MaterialFlow.Connector",
        start_side: Optional[int] = None,
        end_side: Optional[int] = None,
    ) -> dict:
        """
        连接两个物流对象（创建物料流连接）
        
        Args:
            from_object: 源对象路径，如 ".Models.Model.Source"
            to_object: 目标对象路径，如 ".Models.Model.Station"
            connector_class: 连接器类路径，默认 ".MaterialFlow.Connector"
            start_side: 可选，Converter 起点侧边 0=右、1=下、2=左、3=上
            end_side: 可选，Converter 终点侧边
        
        Returns:
            连接结果
        
        Note:
            连接方向为 from_object -> to_object
            使用 .MaterialFlow.Connector.connect(from, to) 创建连接
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")
        
        try:
            class_path = CLASS_LIBRARY.get(connector_class, connector_class)
            args = [from_object, to_object]
            if start_side is not None and end_side is not None:
                args.extend([str(start_side), str(end_side)])
            result = controller.execute_simtalk(f"{class_path}.connect({', '.join(args)})")
            
            return ok(from_object=from_object, to_object=to_object, connector_class=class_path, result=str(result), message=f"已连接: {from_object} -> {to_object}")
        except Exception as e:
            return fail(str(e))
