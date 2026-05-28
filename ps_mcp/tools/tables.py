"""
Tools for Plant Simulation DataTable/DataList style objects.
"""

from mcp.server.fastmcp import FastMCP
from ..controller import get_controller
from .common import fail, ok, parse_value


def register_tools(mcp: FastMCP):
    """Register table/list access tools."""

    @mcp.tool()
    def get_table_cell(table_path: str, column: int, row: int) -> dict:
        """
        读取 DataTable 单元格。

        Plant Simulation 表格索引按 [column,row] 访问。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        cell_path = f"{table_path}[{column},{row}]"
        try:
            return ok(table_path=table_path, column=column, row=row, value=controller.get_value(cell_path))
        except Exception as e:
            return fail(str(e), cell_path=cell_path)

    @mcp.tool()
    def set_table_cell(table_path: str, column: int, row: int, value: str) -> dict:
        """
        设置 DataTable 单元格。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        cell_path = f"{table_path}[{column},{row}]"
        converted = parse_value(value)
        try:
            controller.set_value(cell_path, converted)
            return ok(table_path=table_path, column=column, row=row, value=converted, message="单元格已更新")
        except Exception as e:
            return fail(str(e), cell_path=cell_path)

    @mcp.tool()
    def get_table_range(table_path: str, columns: int, rows: int, start_column: int = 1, start_row: int = 1) -> dict:
        """
        读取一个矩形表格区域。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        values = []
        errors = {}
        for row in range(start_row, start_row + rows):
            row_values = []
            for column in range(start_column, start_column + columns):
                cell_path = f"{table_path}[{column},{row}]"
                try:
                    row_values.append(controller.get_value(cell_path))
                except Exception as e:
                    row_values.append(None)
                    errors[cell_path] = str(e)
            values.append(row_values)
        return ok(table_path=table_path, start_column=start_column, start_row=start_row, columns=columns, rows=rows, values=values, errors=errors or None)

    @mcp.tool()
    def set_table_dimensions(table_path: str, columns: int = 0, rows: int = 0) -> dict:
        """
        设置 DataTable/List 的最大维度。

        DataTable 的 XDim/YDim 是只读的当前占用范围；可写的是 MaxXDim/MaxYDim。
        DataList/DataStack/DataQueue 使用 MaxDim。
        """
        controller = get_controller()
        if not controller.is_connected():
            return fail("未连接到 Plant Simulation")

        updated = {}
        errors = {}

        class_type = "Unknown"
        try:
            class_type = controller.get_class_type(table_path)
        except Exception as e:
            errors["class_type"] = str(e)

        if class_type in ("DataList", "DataStack", "DataQueue", "TimeSequence"):
            max_dim = rows if rows > 0 else columns
            if max_dim <= 0:
                return fail("必须提供 columns 或 rows 中至少一个正数", table_path=table_path, class_type=class_type)
            try:
                controller.set_value(f"{table_path}.MaxDim", max_dim)
                updated["MaxDim"] = max_dim
            except Exception as e:
                errors["MaxDim"] = str(e)
            return ok(table_path=table_path, class_type=class_type, updated=updated, errors=errors or None) if updated else fail("设置表维度失败", table_path=table_path, class_type=class_type, errors=errors)

        if columns > 0:
            try:
                controller.set_value(f"{table_path}.MaxXDim", columns)
                updated["MaxXDim"] = columns
            except Exception as e:
                errors["MaxXDim"] = str(e)
        if rows > 0:
            try:
                controller.set_value(f"{table_path}.MaxYDim", rows)
                updated["MaxYDim"] = rows
            except Exception as e:
                errors["MaxYDim"] = str(e)

        if not updated:
            # Some storage-oriented material-flow objects provide setDim(X,Y); keep this
            # fallback useful for generic callers without pretending DataTable XDim/YDim is writable.
            try:
                if columns > 0 and rows > 0:
                    result = controller.execute_simtalk(f"-> boolean; return {table_path}.setDim({columns}, {rows})")
                elif columns > 0:
                    result = controller.execute_simtalk(f"-> boolean; return {table_path}.setDim({columns})")
                else:
                    result = False
                if result:
                    updated["setDim"] = {"columns": columns, "rows": rows or 1}
            except Exception as e:
                errors["setDim"] = str(e)

        if updated:
            return ok(table_path=table_path, class_type=class_type, updated=updated, errors=errors or None)
        return fail("设置表维度失败", table_path=table_path, class_type=class_type, errors=errors)
