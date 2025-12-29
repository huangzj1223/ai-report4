import asyncio
import os

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_community.utilities import SQLDatabase
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_community.agent_toolkits import SQLDatabaseToolkit

# 加载环境变量
load_dotenv()

# MySQL 数据库连接配置
MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = os.getenv("MYSQL_PORT", "3306")
MYSQL_USER = os.getenv("MYSQL_USER", "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "123456")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "horizon74")

# 构建 MySQL 连接 URI
# 格式: mysql+pymysql://username:password@host:port/database
MYSQL_URI = f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"

# 延迟初始化 - 避免在导入时就连接数据库
_sql_tools_cache = None

# 系统提示词
system_prompt = """
你是一个专为与 MySQL 数据库交互而设计的智能体。
根据输入的问题，你需要生成语法正确的 {dialect} 查询语句，
执行查询后分析结果并返回答案。除非用户明确指定要获取的记录数量，
否则始终将查询结果限制在最多 {top_k} 条。

你可以通过相关列对结果进行排序，以返回数据库中最有价值的信息。
切勿查询特定表的所有列，只需获取与问题相关的列即可。

在执行查询前必须仔细检查语句。若执行过程中出现错误，
应重新编写查询语句并再次尝试。

严禁对数据库执行任何数据操作语言语句（INSERT、UPDATE、DELETE、DROP等）。

开始操作时，你必须始终先查看数据库中的表结构以确定可查询的内容，
切勿跳过这一步骤。

随后应当查询最相关表的模式结构。

根据查询的数据特点选择合适的图表生成工具显示。

当前连接的数据库：{database}
""".format(dialect="MySQL", top_k=10, database=MYSQL_DATABASE)


def get_sql_tools():
    """
    获取 SQL 数据库工具列表（同步函数）
    返回 SQL 工具包中的所有工具
    使用缓存避免重复初始化
    """
    global _sql_tools_cache

    if _sql_tools_cache is None:
        # 首次调用时初始化
        llm = init_chat_model("deepseek-chat")
        sql_db = SQLDatabase.from_uri(MYSQL_URI)
        toolkit = SQLDatabaseToolkit(llm=llm, db=sql_db)
        _sql_tools_cache = toolkit.get_tools()

    return _sql_tools_cache


async def get_mcp_chart_tools():
    """获取 MCP 图表工具（异步函数）"""
    mcp_client = MultiServerMCPClient(
        {
            "mcp_chart_server": {
                "command": "npx",
                "args": ["-y", "@antv/mcp-server-chart"],
                "transport": "stdio",
            }
        }
    )
    chart_tools = await mcp_client.get_tools()
    return chart_tools


async def main():
    """主函数示例 - 用于测试"""
    print(f"=== 连接到 MySQL 数据库: {MYSQL_DATABASE} ===\n")

    # 打印可用的 SQL 工具
    print("=== SQL Database Tools ===")
    sql_tools = get_sql_tools()
    for tool in sql_tools:
        print(f"  • {tool.name}: {tool.description[:80]}...")

    # 获取 MCP 图表工具
    print("\n=== MCP Chart Tools ===")
    try:
        chart_tools = await get_mcp_chart_tools()
        print(f"  共 {len(chart_tools)} 个图表工具可用")
        for tool in chart_tools[:5]:  # 只显示前5个
            print(f"  • {tool.name}")
        if len(chart_tools) > 5:
            print(f"  ... 还有 {len(chart_tools) - 5} 个工具")
    except Exception as e:
        print(f"  ⚠️  获取图表工具失败: {e}")

    print("\n✅ SQL Agent 工具初始化完成！")


if __name__ == "__main__":
    # 运行主函数
    asyncio.run(main())
