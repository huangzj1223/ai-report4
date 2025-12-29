# pip install openpyxlimport asyncio
import asyncio
import os
from typing import List, Dict, Any
from datetime import datetime

from langchain_core.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient
# pip install openpyxl
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side


def get_weather(city: str) -> str:
    """
    获取天气信息（模拟）

    Args:
        city: 城市名称

    Returns:
        str: 天气信息
    """
    return f"{city}的天气是晴天"


def get_zhipu_search_mcp_tools():
    """
    获取智谱搜索MCP工具

    该函数通过MultiServerMCPClient连接到智谱AI的搜索服务，
    并返回可用的工具列表。

    Returns:
        list: 工具列表，包含搜索功能相关的工具

    注意:
        - 使用了SSE(服务器发送事件)作为传输协议
        - 需要网络连接以获取工具信息
        - 使用asyncio运行异步客户端
    """
    # 创建MultiServerMCPClient实例，配置搜索服务的连接参数
    client = MultiServerMCPClient(
        {
            "search": {
                # 搜索服务的API端点URL，包含认证信息
                "url": "https://open.bigmodel.cn/api/mcp/web_search/sse?Authorization=5887610407fa4ac3bbc02d9fe16c4f6e.0NFhv12J2uJA60RN",
                # 使用SSE(服务器发送事件)作为传输协议
                "transport": "sse",
            }
        }
    )

    # 异步获取工具列表并返回
    # 使用asyncio.run()来运行异步方法get_tools()
    tools = asyncio.run(client.get_tools())
    return tools


def get_tavily_search_tools():
    """
    获取Tavily搜索MCP工具

    该函数通过MultiServerMCPClient连接到Tavily搜索服务，
    并返回可用的工具列表。

    Returns:
        list: 工具列表，包含Tavily搜索功能相关的工具

    注意:
        - 使用了streamable_http作为传输协议
        - 需要网络连接以获取工具信息
        - 使用asyncio运行异步客户端
    """
    # 创建MultiServerMCPClient实例，配置Tavily搜索服务的连接参数
    client = MultiServerMCPClient(
        {
            "search": {
                # Tavily搜索服务的API端点URL，包含API密钥
                "url": "https://mcp.tavily.com/mcp/?tavilyApiKey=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",
                # 使用streamable_http作为传输协议
                "transport": "streamable_http",
            }
        }
    )

    # 异步获取工具列表并返回
    # 使用asyncio.run()来运行异步方法get_tools()
    tools = asyncio.run(client.get_tools())
    return tools


def get_playwright_mcp_tools():
    """
    获取Playwright MCP工具

    该函数通过MultiServerMCPClient启动本地Playwright MCP服务，
    并返回可用的工具列表。

    Returns:
        list: 工具列表，包含Playwright浏览器自动化相关的工具

    注意:
        - 使用npm命令启动Playwright MCP服务
        - 使用stdio作为传输协议
        - 需要本地安装Node.js和npm
    """
    # 创建MultiServerMCPClient实例，配置Playwright MCP服务的启动参数
    client = MultiServerMCPClient(
        {
            "playwright_mcp": {
                # 启动命令
                "command": "npx",
                # 启动参数，使用最新版本的@playwright/mcp包
                "args": ["@playwright/mcp@latest"],
                # 使用stdio作为传输协议
                "transport": "stdio",
            }
        }
    )

    # 异步获取工具列表并返回
    tools = asyncio.run(client.get_tools())
    return tools


def get_chrome_mcp_tools():
    """
    获取Chrome MCP工具

    该函数通过MultiServerMCPClient连接到本地Chrome MCP服务，
    并返回可用的工具列表。

    Returns:
        list: 工具列表，包含Chrome浏览器控制相关的工具

    注意:
        - 连接到本地运行的Chrome MCP服务
        - 使用streamable_http作为传输协议
        - 需要在本地启动Chrome MCP服务
    """
    # 创建MultiServerMCPClient实例，配置Chrome MCP服务的连接参数
    client = MultiServerMCPClient(
        {
            "chrome_mcp": {
                # Chrome MCP服务的URL地址
                "url": "http://127.0.0.1:12306/mcp",
                # 使用streamable_http作为传输协议
                "transport": "streamable_http",
            }
        }
    )

    # 异步获取工具列表并返回
    tools = asyncio.run(client.get_tools())
    return tools


def get_mcp_server_chart_tools():
    """
    获取图表生成MCP工具

    该函数通过MultiServerMCPClient启动AntV图表生成服务，
    并返回可用的工具列表。

    Returns:
        list: 工具列表，包含图表生成相关的工具

    注意:
        - 使用npm命令启动AntV图表服务
        - 使用stdio作为传输协议
        - 需要本地安装Node.js和npm
    """
    # 创建MultiServerMCPClient实例，配置图表生成服务的启动参数
    client = MultiServerMCPClient(
        {
            "mcp_server_chart": {
                # 启动命令
                "command": "npx",
                # 启动参数，使用-y选项直接运行远程包
                "args": ["-y", "@antv/mcp-server-chart"],
                # 使用stdio作为传输协议
                "transport": "stdio",
            }
        }
    )

    # 异步获取工具列表并返回
    tools = asyncio.run(client.get_tools())
    return tools


def save_test_case_to_excel(
        test_cases: List[Dict[str, Any]],
        output_file: str = "test_cases.xlsx",
        sheet_name: str = "测试用例",
        append: bool = False,
        columns: List[str] = None,
) -> str:

    """
    将测试用例保存到Excel文件，支持专业格式化。

    此函数可以创建新的Excel文件或向现有文件追加测试用例数据，
    具有自动格式化、列宽调整和完善的错误处理功能。

    参数:
        test_cases: 测试用例列表，每个测试用例是一个字典。
                   示例结构:
                   [
                       {
                           "用例ID": "TC001",
                           "用例标题": "登录功能测试",
                           "前置条件": "用户已注册",
                           "测试步骤": "1. 打开登录页面\n2. 输入用户名和密码\n3. 点击登录按钮",
                           "预期结果": "成功登录并跳转到首页",
                           "优先级": "高",
                           "用例类型": "功能测试"
                       },
                       ...
                   ]
        output_file: Excel文件保存路径，默认为 "test_cases.xlsx"
        sheet_name: 工作表名称，默认为 "测试用例"
        append: 是否追加到现有文件，True表示追加，False表示创建新文件。默认为False
        columns: 可选的列名列表，用于指定列的顺序。
                如果为None，则自动从测试用例的键中检测列名。
                示例: ["用例ID", "用例标题", "优先级", "预期结果"]

    返回:
        str: 成功消息（包含文件路径和保存的测试用例数量）或错误消息

    异常:
        不会抛出异常，所有错误都会被捕获并作为错误消息返回

    使用示例:
        >>> test_data = [
        ...     {"用例ID": "TC001", "用例标题": "登录测试", "优先级": "高"},
        ...     {"用例ID": "TC002", "用例标题": "登出测试", "优先级": "中"}
        ... ]
        >>> result = save_test_cases_to_excel(test_data, "../../../我的测试.xlsx")
        >>> print(result)
        成功创建！已保存 2 条测试用例到文件: /path/to/我的测试.xlsx
    """
    try:
        # 检查测试用例列表是否为空
        if not test_cases:
            return "没有测试用例，请检查输入数据！"

        # 检查测试用例是否为列表类型
        if not isinstance(test_cases, list):
            return "错误，test_case必须是列表！"

        # 如果未指定列名，则从测试用例中提取所有唯一键作为列名
        if columns is None:
            all_keys = []
            for case in test_cases:
                # 检查每个测试用例是否为字典类型
                if not isinstance(case, dict):
                    return f"错误，测试用例必须是字典！当前发现{type(case)}类型！"
                # 收集所有唯一的键作为列名
                for key in case.keys():
                    if key not in all_keys:
                        all_keys.append(key)
            columns = all_keys

        # 检查是否成功提取到列名
        if not columns:
            return "在测试用例中没找到任何列！"

        # 定义Excel样式
        # 表头字体样式：Arial字体，粗体，12号字，黑色
        header_font = Font(name="Arial", bold=True, size=12, color="FF000000")
        # 表头填充色：灰色填充
        header_fill = PatternFill(start_color="FFC0C0C0", end_color="FFC0C0C0", fill_type="solid")
        # 表头对齐方式：水平居中，垂直居中，自动换行
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        # 单元格字体样式：Arial字体，12号字，黑色
        cell_font = Font(name="Arial", size=12, color="FF000000")
        # 单元格对齐方式：水平居中，垂直居中，自动换行
        cell_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        # 边框样式：细线黑色边框
        thin_border = Border(
            left=Side(style='thin', color="FF000000"),
            right=Side(style='thin', color="FF000000"),
            top=Side(style='thin', color="FF000000"),
            bottom=Side(style='thin', color="FF000000")
        )

        # 根据append参数决定是追加还是新建文件
        if append and os.path.exists(output_file):
            try:
                # 加载现有的Excel文件
                wb = load_workbook(output_file)
                # 如果工作表已存在则使用该工作表，否则创建新工作表
                if sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    # 计算起始行号（在最后一行之后）
                    start_row = ws.max_row + 1
                else:
                    # 创建新的工作表
                    ws = wb.create_sheet(sheet_name)
                    start_row = 1
            except Exception as e:
                return f"错误，无法打开文件{str(e)}！请检查文件是否存在或权限是否正确！"
        else:
            # 创建新的工作簿
            wb = Workbook()
            ws = wb.active
            ws.title = sheet_name
            start_row = 1

        # 如果是新建工作表或者新文件，则添加表头
        if start_row == 1:
            for col_idx, header in enumerate(columns, start=1):
                cell = ws.cell(row=1, column=col_idx, value=header)
                cell.font = header_font
                cell.fill = header_fill
                cell.alignment = header_alignment
                cell.border = thin_border
            # 数据起始行设为第2行
            start_row = 2

        # 写入测试用例数据
        for row_idx, test_case in enumerate(test_cases, start=start_row):
            for col_idx, column_name in enumerate(columns, start=1):
                # 获取对应字段的值，如果不存在则为空字符串
                value = test_case.get(column_name, "")
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = cell_font
                cell.alignment = cell_alignment
                cell.border = thin_border

        # 自动调整列宽
        for col_idx, column_name in enumerate(columns, start=1):
            column_letter = ws.cell(row=1, column=col_idx).column_letter
            # 根据列名模式设置默认宽度
            # ID、优先级、类型、状态等短字段：15个字符宽度
            if any(keyword in column_name.lower() for keyword in ['id', 'priority', 'type', 'status', '优先级', '类型', '状态']):
                ws.column_dimensions[column_letter].width = 15
            # 标题、名称、摘要等中等字段：30个字符宽度
            elif any(keyword in column_name.lower() for keyword in ['title', 'name', 'summary', '标题', '名称', '摘要']):
                ws.column_dimensions[column_letter].width = 30
            # 步骤、结果、描述、详情等长字段：50个字符宽度
            elif any(keyword in column_name.lower() for keyword in
                     ['step', 'result', 'description', 'detail', '步骤', '结果', '描述', '详情', '条件']):
                ws.column_dimensions[column_letter].width = 50
            # 其他字段：25个字符宽度
            else:
                ws.column_dimensions[column_letter].width = 25

        # 设置行高以提高可读性
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
            ws.row_dimensions[row[0].row].height = 30

        # 保存文件
        try:
            wb.save(output_file)
        except PermissionError:
            return f"错误：权限被拒绝。文件 '{output_file}' 可能正在其他程序中打开。"
        except Exception as e:
            return f"错误：保存文件失败: {str(e)}"

        # 生成成功消息
        mode_text = "追加" if (append and os.path.exists(output_file)) else "创建"
        abs_path = os.path.abspath(output_file)
        return f"成功{mode_text}！已保存 {len(test_cases)} 条测试用例到文件: {abs_path}"

    except Exception as e:
        return f"未预期的错误: {str(e)}"



def save_test_cases_to_excel(
        test_cases:List[Dict[str, Any]],
        output_file:str="test_cases.xlsx",
        sheet_name:str="测试用例",
        append:bool=False,
        columns:List[str]=None,
)-> str:
    """
    将测试用例保存到Excel文件，支持专业格式化。

    此函数可以创建新的Excel文件或向现有文件追加测试用例数据，
    具有自动格式化、列宽调整和完善的错误处理功能。

    参数:
        test_cases: 测试用例列表，每个测试用例是一个字典。
                   示例结构:
                   [
                       {
                           "用例ID": "TC001",
                           "用例标题": "登录功能测试",
                           "前置条件": "用户已注册",
                           "测试步骤": "1. 打开登录页面\n2. 输入用户名和密码\n3. 点击登录按钮",
                           "预期结果": "成功登录并跳转到首页",
                           "优先级": "高",
                           "用例类型": "功能测试"
                       },
                       ...
                   ]
        file_path: Excel文件保存路径，默认为 "test_cases.xlsx"
        sheet_name: 工作表名称，默认为 "测试用例"
        append: 是否追加到现有文件，True表示追加，False表示创建新文件。默认为False
        columns: 可选的列名列表，用于指定列的顺序。
                如果为None，则自动从测试用例的键中检测列名。
                示例: ["用例ID", "用例标题", "优先级", "预期结果"]

    返回:
        str: 成功消息（包含文件路径和保存的测试用例数量）或错误消息

    异常:
        不会抛出异常，所有错误都会被捕获并作为错误消息返回

    使用示例:
        >>> test_data = [
        ...     {"用例ID": "TC001", "用例标题": "登录测试", "优先级": "高"},
        ...     {"用例ID": "TC002", "用例标题": "登出测试", "优先级": "中"}
        ... ]
        >>> result = save_test_cases_to_excel(test_data, "../../../我的测试.xlsx")
        >>> print(result)
        成功创建！已保存 2 条测试用例到文件: /path/to/我的测试.xlsx
    """
    try :
        if not test_cases:
            return "没有测试用例，请检查输入数据！"
        if not isinstance(test_cases, list):
            return "错误，test_case必须是列表！"
        if columns is None:
            all_keys=[]
            for case in test_cases:
                if not isinstance(case, dict):
                    return f"错误，测试用例必须是字典！当前发现{type(case)}类型！"
                for key in case.keys():
                    if key not in all_keys:
                        all_keys.append(key)
            columns=all_keys
        if not columns:
            return "在测试用例中没找到任何列！"
        header_font=Font(name="Arial", bold=True, size=12, color="FF000000")
        header_fill=PatternFill(start_color="FFC0C0C0", end_color="FFC0C0C0", fill_type="solid")
        header_alignment=Alignment(horizontal="center", vertical="center",wrap_text=True)
        cent_font=Font(name="Arial", size=12, color="FF000000")
        cent_alignment=Alignment(horizontal="center", vertical="center",wrap_text=True)
        thin_border=Border(left=Side (style='thin',color="FF000000"),
                           right=Side (style='thin',color="FF000000"),
                            top=Side (style='thin',color="FF000000"),
                            bottom=Side (style='thin',color="FF000000"))
        if append and os.path.exists(output_file):
            try:
                wb=load_workbook(output_file)
                if sheet_name in wb.sheetnames:
                    ws=wb[sheet_name]
                    start_row=ws.max_row+1
                else:
                    ws=wb.create_sheet(sheet_name)
                    start_row=1
            except Exception as e:
                return f"错误，无法打开文件{str(e)}！请检查文件是否存在或权限是否正确！"
        else:
            wb=Workbook()
            ws=wb.active
            ws.title=sheet_name
            start_row=1
        if start_row==1:
            for col_idx,header in enumerate(columns,start=1):
                cell=ws.cell(row=1,column=col_idx,value=header)
                cell.font=header_font
                cell.fill=header_fill
                cell.alignment=header_alignment
                cell.border=thin_border
            start_row=2
        for row_idx, test_case in enumerate(test_cases, start=start_row):
            for col_idx, column_name in enumerate(columns, start=1):
                value = test_case.get(column_name, "")
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = cent_font
                cell.alignment = cent_alignment
                cell.border = thin_border
        for col_idx,column_name in enumerate(columns,start=1):
            column_letter=ws.cell(row=1,column=col_idx).column_letter
            # 根据列名模式设置默认宽度
            # ID、优先级、类型、状态等短字段：15个字符宽度
            if any(keyword in column_name.lower() for keyword in ['id', 'priority', 'type', 'status', '优先级', '类型', '状态']):
                ws.column_dimensions[column_letter].width = 15
            # 标题、名称、摘要等中等字段：30个字符宽度
            elif any(keyword in column_name.lower() for keyword in ['title', 'name', 'summary', '标题', '名称', '摘要']):
                ws.column_dimensions[column_letter].width = 30
            # 步骤、结果、描述、详情等长字段：50个字符宽度
            elif any(keyword in column_name.lower() for keyword in
                     ['step', 'result', 'description', 'detail', '步骤', '结果', '描述', '详情', '条件']):
                ws.column_dimensions[column_letter].width = 50
            # 其他字段：25个字符宽度
            else:
                ws.column_dimensions[column_letter].width = 25

        # 设置行高以提高可读性
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
            ws.row_dimensions[row[0].row].height = 30

        # 保存文件
        try:
            wb.save(output_file)
        except PermissionError:
            return f"错误：权限被拒绝。文件 '{output_file}' 可能正在其他程序中打开。"
        except Exception as e:
            return f"错误：保存文件失败: {str(e)}"

        # 生成成功消息
        mode_text = "追加" if (append and os.path.exists(output_file)) else "创建"
        abs_path = os.path.abspath(output_file)
        return f"成功{mode_text}！已保存 {len(test_cases)} 条测试用例到文件: {abs_path}"

    except Exception as e:
        return f"未预期的错误: {str(e)}"


