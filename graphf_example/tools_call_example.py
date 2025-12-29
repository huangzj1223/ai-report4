from langchain_core.tools import tool
from langgraph.graph import MessagesState

from src.file_rag.core.llms import get_default_model


@ tool
def multiply(a: int, b: int) -> int:
    """Multiply two numbers."""
    return a * b
@tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b
@tool
def subtract(a: int, b: int) -> int:
    """Subtract two numbers."""
    return a - b
@tool
def divide(a: int, b: int) -> float:
    """Divide two numbers."""
    return a / b
tools=[multiply, add, subtract, divide]
def test_case_generate(state: MessagesState):
    """编写测试用例节点 - 直接与大模型交互"""
    llm=get_default_model()
    prompt=f"""
        你是一个专业的测试工程师，请根据以下需求编写测试用例：
        需求描述：
        用户登录功能，包括用户名和密码输入，登录验证，结果返回等。
        请生成详细的测试用例，包括以下字段：
        - 用例ID
        - 用例标题
        - 前置条件
        - 测试步骤
        - 预期结果
        - 优先级
        - 用例类型
        请严格以JSON数组格式返回测试用例列表，示例格式：
        [
            {{
                        "is_approved": true/false,
        "feedback": "具体的反馈意见（如果不通过，请详细说明问题和改进建议）"
    }}

    注意：只返回JSON对象，不要有其他文字说明。
    """
    modle_with_tools=llm.with_tools(tools)
    result=modle_with_tools.invoke(state["messages"])
