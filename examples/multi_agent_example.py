"""
多智能体组合示例
演示如何将测试用例生成智能体与其他智能体组合使用

主要包含三种组合方式：
1. 顺序组合 - 简单串联多个Agent
2. Supervisor模式 - 主控Agent分派任务给子Agent  
3. 子图嵌套 - 将测试用例工作流作为子图嵌入
"""

from typing import Literal
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState
from langgraph.prebuilt import create_react_agent

from src.file_rag.core.llms import get_default_model
from testcase_generate.test_case_generate_agent import build_workflow as build_test_case_workflow

load_dotenv("../.env")

# ============================================================
# 方式1: 顺序组合 - 将测试用例生成作为流程的一环
# ============================================================

class SequentialState(MessagesState):
    """顺序组合的状态"""
    requirement: str  # 需求描述
    test_cases: str   # 生成的测试用例
    final_result: str # 最终结果


def requirement_analysis_node(state: SequentialState):
    """需求分析节点 - 分析用户需求"""
    llm = get_default_model()
    
    user_input = state["messages"][-1].content if state["messages"] else ""
    
    prompt = f"""
    你是一个需求分析专家。请分析以下用户需求，提取关键功能点：
    
    用户需求：{user_input}
    
    请输出：
    1. 功能模块划分
    2. 主要功能点列表
    3. 需要测试的场景
    """
    
    response = llm.invoke([HumanMessage(content=prompt)])
    
    return {
        "messages": state["messages"] + [response],
        "requirement": response.content
    }


def test_case_generation_node(state: SequentialState):
    """测试用例生成节点 - 调用测试用例生成子工作流"""
    
    # 获取需求分析结果
    requirement = state.get("requirement", "")
    
    # 构建测试用例生成工作流
    test_case_graph = build_test_case_workflow()
    
    # 运行子工作流
    # 注意：这里可以将需求传递给子工作流
    result = test_case_graph.invoke({
        "messages": [HumanMessage(content=f"请根据以下需求生成测试用例：\n{requirement}")],
        "review_count": 0,
        "test_cases": []
    })
    
    return {
        "messages": state["messages"] + [AIMessage(content="测试用例已生成")],
        "test_cases": result.get("test_cases", ""),
        "final_result": result["messages"][-1].content if result.get("messages") else ""
    }


def build_sequential_workflow():
    """构建顺序组合工作流"""
    workflow = StateGraph(SequentialState)
    
    workflow.add_node("需求分析", requirement_analysis_node)
    workflow.add_node("测试用例生成", test_case_generation_node)
    
    workflow.add_edge(START, "需求分析")
    workflow.add_edge("需求分析", "测试用例生成")
    workflow.add_edge("测试用例生成", END)
    
    return workflow.compile()


# ============================================================
# 方式2: Supervisor 模式 - 主控Agent协调多个子Agent
# ============================================================

# 定义可用的Agent成员
MEMBERS = ["测试用例专家", "需求分析专家", "数据查询专家"]

class SupervisorState(MessagesState):
    """Supervisor模式的状态"""
    next_agent: str  # 下一个要执行的Agent


def supervisor_node(state: SupervisorState):
    """Supervisor节点 - 决定下一步由哪个Agent处理"""
    llm = get_default_model()
    
    system_prompt = f"""
    你是一个任务协调者(Supervisor)。根据用户的请求和当前对话，决定下一步应该由哪个专家处理。
    
    可用的专家：
    - 测试用例专家：负责生成和优化测试用例
    - 需求分析专家：负责分析和理解需求
    - 数据查询专家：负责查询数据库获取相关数据
    - FINISH：如果任务已完成
    
    请只回复专家名称或FINISH，不要有其他内容。
    """
    
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    next_agent = response.content.strip()
    
    # 验证返回的Agent名称
    if next_agent not in MEMBERS and next_agent != "FINISH":
        next_agent = "FINISH"
    
    return {"next_agent": next_agent}


def test_case_expert_node(state: SupervisorState):
    """测试用例专家节点"""
    llm = get_default_model()
    
    prompt = """
    你是测试用例专家。请根据对话内容生成或优化测试用例。
    
    要求：
    1. 覆盖正常场景、异常场景和边界场景
    2. 测试步骤清晰可执行
    3. 预期结果明确
    """
    
    messages = [SystemMessage(content=prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    return {"messages": state["messages"] + [AIMessage(content=f"[测试用例专家]\n{response.content}")]}


def requirement_expert_node(state: SupervisorState):
    """需求分析专家节点"""
    llm = get_default_model()
    
    prompt = """
    你是需求分析专家。请分析用户需求，提取关键信息和功能点。
    """
    
    messages = [SystemMessage(content=prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    return {"messages": state["messages"] + [AIMessage(content=f"[需求分析专家]\n{response.content}")]}


def data_expert_node(state: SupervisorState):
    """数据查询专家节点"""
    llm = get_default_model()
    
    prompt = """
    你是数据查询专家。请根据需要提供相关的数据查询支持。
    """
    
    messages = [SystemMessage(content=prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    return {"messages": state["messages"] + [AIMessage(content=f"[数据查询专家]\n{response.content}")]}


def route_from_supervisor(state: SupervisorState) -> Literal["测试用例专家", "需求分析专家", "数据查询专家", END]:
    """路由函数 - 根据Supervisor决策路由到对应Agent"""
    next_agent = state.get("next_agent", "FINISH")
    
    if next_agent == "FINISH":
        return END
    elif next_agent == "测试用例专家":
        return "测试用例专家"
    elif next_agent == "需求分析专家":
        return "需求分析专家"
    elif next_agent == "数据查询专家":
        return "数据查询专家"
    else:
        return END


def build_supervisor_workflow():
    """构建Supervisor模式工作流"""
    workflow = StateGraph(SupervisorState)
    
    # 添加节点
    workflow.add_node("Supervisor", supervisor_node)
    workflow.add_node("测试用例专家", test_case_expert_node)
    workflow.add_node("需求分析专家", requirement_expert_node)
    workflow.add_node("数据查询专家", data_expert_node)
    
    # 添加边
    workflow.add_edge(START, "Supervisor")
    workflow.add_conditional_edges("Supervisor", route_from_supervisor)
    
    # 每个专家完成后返回Supervisor
    for member in MEMBERS:
        workflow.add_edge(member, "Supervisor")
    
    return workflow.compile()


# ============================================================
# 方式3: 将测试用例工作流作为工具使用
# ============================================================

def generate_test_cases_tool(requirement: str) -> str:
    """
    测试用例生成工具 - 将整个测试用例工作流封装为一个工具
    
    Args:
        requirement: 需求描述
        
    Returns:
        生成的测试用例结果
    """
    # 构建测试用例生成工作流
    test_case_graph = build_test_case_workflow()
    
    # 运行工作流
    result = test_case_graph.invoke({
        "messages": [HumanMessage(content=requirement)],
        "review_count": 0,
        "test_cases": []
    })
    
    return result.get("test_cases", "生成失败")


def build_agent_with_test_tool():
    """构建带有测试用例生成工具的Agent"""
    from langchain_core.tools import tool
    
    @tool
    def generate_test_cases(requirement: str) -> str:
        """根据需求生成测试用例。当用户需要生成测试用例时使用此工具。"""
        return generate_test_cases_tool(requirement)
    
    llm = get_default_model()
    
    # 使用 create_react_agent 创建带工具的Agent
    agent = create_react_agent(
        model=llm,
        tools=[generate_test_cases],
    )
    
    return agent


# ============================================================
# 运行示例
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("多智能体组合示例")
    print("=" * 60)
    
    # 选择运行哪种模式
    mode = input("\n请选择运行模式：\n1. 顺序组合\n2. Supervisor模式\n3. 工具模式\n请输入(1/2/3): ").strip()
    
    user_input = "请为用户登录功能生成测试用例，包括用户名密码登录、记住密码、忘记密码等功能"
    
    if mode == "1":
        print("\n--- 运行顺序组合模式 ---")
        graph = build_sequential_workflow()
        result = graph.invoke({
            "messages": [HumanMessage(content=user_input)],
            "requirement": "",
            "test_cases": "",
            "final_result": ""
        })
        print(f"\n最终结果：\n{result.get('final_result', '')}")
        
    elif mode == "2":
        print("\n--- 运行Supervisor模式 ---")
        graph = build_supervisor_workflow()
        result = graph.invoke({
            "messages": [HumanMessage(content=user_input)],
            "next_agent": ""
        })
        print("\n对话记录：")
        for msg in result.get("messages", []):
            print(f"\n{msg.content[:200]}...")
            
    elif mode == "3":
        print("\n--- 运行工具模式 ---")
        agent = build_agent_with_test_tool()
        result = agent.invoke({
            "messages": [HumanMessage(content=user_input)]
        })
        print(f"\n结果：\n{result['messages'][-1].content}")
        
    else:
        print("无效的选择")
    
    print("\n" + "=" * 60)
    print("执行完成！")

