from dotenv import load_dotenv
from typing import Literal
import json
import re
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState

from file_rag.core.llms import deepseek_model
from file_rag.tools.tools import save_test_cases_to_excel

load_dotenv("../../.env")

# 定义状态
class TestCaseState(MessagesState):
    review_count: int
    test_cases: list
    requirement: str  # 新增：外部传入的需求描述

# 节点1：编写测试用例
def write_test_case_node(state: TestCaseState):
    """编写测试用例节点 - 直接与大模型交互"""
    # 初始化模型
    llm = deepseek_model

    # 获取需求描述 - 优先从state获取，其次从messages获取，最后使用默认值
    requirement = state.get("requirement", "")
    if not requirement and state.get("messages"):
        # 尝试从第一条消息获取需求
        first_msg = state["messages"][0]
        if hasattr(first_msg, 'content'):
            requirement = first_msg.content

    # 如果仍然没有需求，使用默认需求
    if not requirement:
        requirement = "用户登录功能，包括用户名和密码输入，登录验证，结果返回等。"

    # 检查是否有评审反馈，如果有则加入到提示词中
    review_feedback = ""
    if state.get("review_count", 0) > 0:
        # 获取上一次评审的反馈
        messages = state.get("messages", [])
        if messages:
            last_message = messages[-1].content
            review_feedback = f"\n\n上一次评审反馈：\n{last_message}\n\n请根据反馈修改测试用例。"

    # 构造提示词，要求模型生成测试用例
    prompt = f"""
    你是一个专业的测试工程师，请根据以下需求编写测试用例：

    需求描述：
    {requirement}

    请生成详细的测试用例，包括以下字段：
    - 用例ID
    - 用例标题
    - 前置条件
    - 测试步骤
    - 预期结果
    - 优先级
    - 用例类型
    {review_feedback}

    请严格以JSON数组格式返回测试用例列表，示例格式：
    [
        {{
            "用例ID": "TC001",
            "用例标题": "正常登录测试",
            "前置条件": "用户已注册",
            "测试步骤": "1. 打开登录页面\\n2. 输入正确的用户名和密码\\n3. 点击登录按钮",
            "预期结果": "成功登录并跳转到首页",
            "优先级": "高",
            "用例类型": "功能测试"
        }}
    ]

    注意：只返回JSON数组，不要有其他文字说明。
    """

    # 调用模型生成测试用例
    response = llm.invoke([HumanMessage(content=prompt)])

    # 更新状态 - 追加消息而不是覆盖
    return {
        "messages": state.get("messages", []) + [response],
        "test_cases": response.content
    }

# 节点2：测试用例评审
def review_test_case_node(state: TestCaseState):
    """测试用例评审节点 - 直接与大模型交互"""
    # 初始化模型
    llm = deepseek_model

    # 获取当前测试用例
    test_cases = state.get("test_cases", "")

    # 构造评审提示词
    prompt = f"""
    你是一个严格的测试专家，请评审以下测试用例：

    {test_cases}

    请检查以下方面：
    1. 用例是否覆盖了主要功能场景（正常场景、异常场景、边界场景）
    2. 用例描述是否清晰明确
    3. 测试步骤是否完整可执行
    4. 预期结果是否正确
    5. 是否包含了必要的前置条件
    6. 优先级设置是否合理

    请严格以JSON格式返回评审结果，格式如下：
    {{
        "is_approved": true/false,
        "feedback": "具体的反馈意见（如果不通过，请详细说明问题和改进建议）"
    }}

    注意：只返回JSON对象，不要有其他文字说明。
    """

    # 调用模型进行评审
    response = llm.invoke([HumanMessage(content=prompt)])

    # 更新评审次数
    review_count = state.get("review_count", 0) + 1

    # 更新状态
    return {
        "messages": state["messages"] + [response],
        "review_count": review_count
    }

# 节点3：将测试用例保存到Excel文件中
def write_excel_node(state: TestCaseState):
    """保存测试用例到Excel文件"""
    # 获取测试用例字符串
    test_cases_str = state.get("test_cases", "")

    try:
        # 尝试从字符串中提取JSON数组
        # 使用正则表达式查找JSON数组
        json_match = re.search(r'\[[\s\S]*\]', test_cases_str)
        if json_match:
            json_str = json_match.group(0)
            test_cases_list = json.loads(json_str)
        else:
            # 如果没有找到JSON数组，尝试直接解析
            test_cases_list = json.loads(test_cases_str)

        # 调用保存函数
        result = save_test_cases_to_excel(test_cases_list, "../../我的测试.xlsx")

    except json.JSONDecodeError as e:
        result = f"错误：无法解析测试用例JSON格式: {str(e)}\n原始内容：{test_cases_str[:200]}"
    except Exception as e:
        result = f"错误：保存测试用例时出现异常: {str(e)}"

    # 返回结果消息
    return {"messages": state["messages"] + [AIMessage(content=result)]}

# 条件边（节点4）逻辑判断
def route_based_on_review(state: TestCaseState) -> Literal["节点3", "节点1"]:
    """
    条件边逻辑判断，控制边的走向
    - 如果评审通过 或 评审次数>=3，则进入节点3（保存）
    - 否则返回节点1（重新编写）
    """
    # 获取评审结果和评审次数
    review_count = state.get("review_count", 0)
    last_message = state["messages"][-1].content if state["messages"] else ""

    # 尝试解析JSON格式的评审结果
    is_approved = False
    try:
        # 尝试从消息中提取JSON
        json_match = re.search(r'\{[\s\S]*\}', last_message)
        if json_match:
            json_str = json_match.group(0)
            review_result = json.loads(json_str)
            is_approved = review_result.get("is_approved", False)
        else:
            # 如果没有JSON格式，使用简单的关键词判断
            is_approved = "通过" in last_message or "approved" in last_message.lower() or '"is_approved": true' in last_message.lower()
    except:
        # 解析失败，使用关键词判断
        is_approved = "通过" in last_message or "approved" in last_message.lower()

    # 如果通过评审或评审次数>=3次，则进入节点3，否则回到节点1
    if is_approved or review_count >= 3:
        return "节点3"
    else:
        return "节点1"

# 构建工作流
def build_workflow():
    """构建LangGraph工作流"""
    # 创建状态图
    workflow = StateGraph(TestCaseState)

    # 添加节点（注意：节点函数不需要@tool装饰器）
    workflow.add_node("节点1", write_test_case_node)
    workflow.add_node("节点2", review_test_case_node)
    workflow.add_node("节点3", write_excel_node)

    # 添加边
    workflow.add_edge(START, "节点1")  # 开始 -> 节点1
    workflow.add_edge("节点1", "节点2")  # 节点1 -> 节点2
    workflow.add_conditional_edges("节点2", route_based_on_review)  # 节点2 -> 条件边
    workflow.add_edge("节点3", END)  # 节点3 -> 结束

    # 编译工作流
    graph = workflow.compile()
    return graph


# ============================================================
# 便捷接口 - 供其他Agent调用
# ============================================================

def generate_test_cases(requirement: str, output_file: str = "test_cases.xlsx") -> dict:
    """
    生成测试用例的便捷接口 - 供其他Agent调用

    Args:
        requirement: 需求描述
        output_file: 输出的Excel文件名

    Returns:
        dict: 包含以下键的字典
            - success: 是否成功
            - test_cases: 生成的测试用例(JSON字符串)
            - message: 执行结果消息
            - review_count: 评审次数
    """
    graph = build_workflow()

    # 初始状态 - 传入需求
    initial_state = {
        "messages": [HumanMessage(content=requirement)],
        "review_count": 0,
        "test_cases": [],
        "requirement": requirement
    }

    try:
        # 运行工作流（提高递归上限，避免默认25导致的早停）
        result = graph.invoke(initial_state, config={"recursion_limit": 60})

        return {
            "success": True,
            "test_cases": result.get("test_cases", ""),
            "message": result["messages"][-1].content if result.get("messages") else "执行完成",
            "review_count": result.get("review_count", 0)
        }
    except Exception as e:
        return {
            "success": False,
            "test_cases": "",
            "message": f"执行失败: {str(e)}",
            "review_count": 0
        }


# 运行工作流
if __name__ == "__main__":
    print("开始执行测试用例生成工作流...")
    print("=" * 60)

    graph = build_workflow()

    # 初始状态
    initial_state = {
        "messages": [],
        "review_count": 0,
        "test_cases": []
    }

    # 运行工作流
    result = graph.invoke(initial_state)

    # 打印结果
    print("\n" + "=" * 60)
    print("工作流执行完成！")
    print("=" * 60)
    print(f"评审次数: {result.get('review_count', 0)}")
    print(f"\n最终消息数量: {len(result.get('messages', []))}")
    if result.get('messages'):
        print(f"\n最后一条消息内容:\n{result['messages'][-1].content}")
    print("=" * 60)