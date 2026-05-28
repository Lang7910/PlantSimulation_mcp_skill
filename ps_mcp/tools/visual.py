"""
可视化工具 - 截图等

用于多模态 LLM 分析 Plant Simulation 界面
"""

import os
from mcp.server.fastmcp import FastMCP
from ..controller import get_controller


def _get_monitors():
    """Return monitor metadata without requiring screeninfo."""
    try:
        from screeninfo import get_monitors

        return [
            {
                "index": i,
                "name": m.name,
                "width": m.width,
                "height": m.height,
                "x": m.x,
                "y": m.y,
                "is_primary": m.is_primary,
            }
            for i, m in enumerate(get_monitors())
        ]
    except ImportError:
        pass

    try:
        import win32api

        monitors = []
        for i, (handle, _, rect) in enumerate(win32api.EnumDisplayMonitors()):
            info = win32api.GetMonitorInfo(handle)
            left, top, right, bottom = rect
            monitors.append(
                {
                    "index": i,
                    "name": info.get("Device", f"Monitor {i}"),
                    "width": right - left,
                    "height": bottom - top,
                    "x": left,
                    "y": top,
                    "is_primary": bool(info.get("Flags", 0) & 1),
                }
            )
        return monitors
    except Exception:
        pass

    from PIL import ImageGrab

    image = ImageGrab.grab(all_screens=True)
    return [
        {
            "index": 0,
            "name": "All screens",
            "width": image.width,
            "height": image.height,
            "x": 0,
            "y": 0,
            "is_primary": True,
        }
    ]


def register_tools(mcp: FastMCP):
    """注册可视化工具"""
    
    @mcp.tool()
    def list_monitors() -> dict:
        """
        列出所有可用的显示器
        
        Returns:
            显示器列表，包含每个显示器的索引和尺寸
        """
        try:
            monitors = _get_monitors()
            
            return {
                "success": True,
                "count": len(monitors),
                "monitors": monitors
            }
        except ImportError:
            return {"success": False, "error": "需要安装 Pillow: pip install Pillow"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @mcp.tool()
    def capture_screenshot(save_path: str, monitor_index: int = -1) -> dict:
        """
        截取屏幕并保存为图片
        
        Args:
            save_path: 图片保存路径，如 "D:/screenshots/screen.png"
                       支持 .png 和 .jpg 格式
            monitor_index: 显示器索引，-1 表示截取所有屏幕
                          使用 list_monitors 获取可用显示器
        
        Returns:
            截图结果，包含保存路径
        
        Note:
            多模态 LLM 可以读取保存的图片文件来分析界面
        """
        try:
            from PIL import ImageGrab
            
            # 验证路径
            if not save_path:
                return {"success": False, "error": "必须提供保存路径 save_path"}
            
            # 确保目录存在
            save_dir = os.path.dirname(save_path)
            if save_dir and not os.path.exists(save_dir):
                os.makedirs(save_dir, exist_ok=True)
            
            if monitor_index >= 0:
                # 截取指定显示器
                try:
                    monitors = _get_monitors()
                    
                    if monitor_index >= len(monitors):
                        return {"success": False, "error": f"显示器索引超出范围，共有 {len(monitors)} 个显示器"}
                    
                    m = monitors[monitor_index]
                    bbox = (m["x"], m["y"], m["x"] + m["width"], m["y"] + m["height"])
                    screenshot = ImageGrab.grab(bbox=bbox)
                except ImportError:
                    return {"success": False, "error": "需要安装 Pillow: pip install Pillow"}
            else:
                # 截取所有屏幕
                screenshot = ImageGrab.grab(all_screens=True)
            
            # 保存图片
            screenshot.save(save_path)
            
            return {
                "success": True,
                "path": save_path,
                "size": {"width": screenshot.width, "height": screenshot.height},
                "monitor": monitor_index if monitor_index >= 0 else "all",
                "message": f"截图已保存到: {save_path}"
            }
                
        except ImportError:
            return {"success": False, "error": "需要安装 Pillow: pip install Pillow"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # 注意: PS 没有 savePicture 方法，无法直接导出 Frame 视图
    # 如需获取 Frame 视图，可以使用 capture_screenshot 截取整个屏幕
    
    
    @mcp.tool()
    def get_frame_statistics(frame_path: str, save_path: str = "") -> dict:
        """
        获取指定 Frame 的统计信息
        
        Args:
            frame_path: Frame 路径，如 ".Models.Model"
            save_path: CSV 保存路径，为空则使用临时文件
        
        Returns:
            Frame 中所有对象的统计信息（Entries, Exits, Contents 等）
        
        Note:
            使用 Frame 的 statistics 方法导出统计数据
        """
        controller = get_controller()
        
        if not controller.is_connected():
            return {"success": False, "error": "未连接到 Plant Simulation"}
        
        try:
            import tempfile
            import csv
            
            # 如果没有指定保存路径，使用临时文件
            if not save_path:
                save_path = os.path.join(tempfile.gettempdir(), "ps_statistics.csv")
            
            # 调用 statistics 方法导出到 CSV 文件
            controller.execute_simtalk(f'{frame_path}.statistics("{save_path}")')
            
            # 读取 CSV 文件内容
            if os.path.exists(save_path):
                stats_data = []
                with open(save_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f, delimiter=';')
                    for row in reader:
                        stats_data.append(dict(row))
                
                return {
                    "success": True,
                    "frame": frame_path,
                    "file": save_path,
                    "count": len(stats_data),
                    "statistics": stats_data,
                    "message": f"已获取 {len(stats_data)} 个对象的统计信息"
                }
            else:
                return {"success": False, "error": "statistics 未生成文件"}
                
        except Exception as e:
            return {"success": False, "error": str(e)}

