"""
Supervisor 模式详解 - 带详细注释

核心思想：
1. Supervisor（主管）是一个特殊的Agent，负责任务调度
2. 多个专家Agent各司其职，处理特定类型的任务
3. Supervisor根据对话上下文，动态决定下一步由谁处理
4. 形成一个循环：Supervisor → 专家 → Supervisor → ... → 结束

优点：
- 灵活：可以根据任务动态选择处理者
- 可扩展：轻松添加新的专家Agent
- 智能：利用LLM的理解能力做任务分派
"""

from typing import Literal
from dotenv import load_dotenv

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START
from langgraph.graph.message import MessagesState

from src.file_rag.core.llms import get_default_model

load_dotenv("../.env")


# ============================================================
# 第一步：定义状态 (State)
# ============================================================

class SupervisorState(MessagesState):
    """
    Supervisor 模式的状态定义
    
    继承自 MessagesState，自动包含 messages 字段用于存储对话历史
    
    Attributes:
        messages: list - 对话消息历史（继承自MessagesState）
        next_agent: str - Supervisor决定的下一个要执行的Agent名称
    """
    next_agent: str  # 关键字段：存储Supervisor的决策结果


# ============================================================
# 第二步：定义可用的专家成员
# ============================================================

# 定义所有可用的专家Agent列表
# Supervisor只能从这些选项中选择（或选择FINISH结束）
MEMBERS = ["测试用例专家", "需求分析专家", "数据查询专家"]


# ============================================================
# 第三步：定义 Supervisor 节点（核心！）
# ============================================================

def supervisor_node(state: SupervisorState):
    """
    Supervisor 节点 - 任务调度的核心
    
    工作原理：
    1. 接收当前状态（包含对话历史）
    2. 构造提示词，让LLM扮演"任务协调者"角色
    3. LLM分析对话内容，决定下一步应该由哪个专家处理
    4. 返回决策结果
    
    Args:
        state: 当前状态，包含messages对话历史
        
    Returns:
        dict: 包含next_agent字段，指示下一个要执行的Agent
    """
    llm = get_default_model()
    
    # 构造Supervisor的系统提示词 - 这是核心！
    # 告诉LLM它的角色和可选项
    system_prompt = f"""
你是一个任务协调者(Supervisor)。你的职责是分析用户的请求和当前对话进展，
决定下一步应该由哪个专家来处理任务。

## 可用的专家团队：

1. **测试用例专家**
   - 职责：生成测试用例、优化测试方案、编写测试文档
   - 何时选择：用户需要测试用例、测试方案、测试相关的内容

2. **需求分析专家**  
   - 职责：分析用户需求、提取功能点、理清业务逻辑
   - 何时选择：用户提供了需求文档、需要理解需求、需要需求分析

3. **数据查询专家**
   - 职责：查询数据库、获取数据、数据分析
   - 何时选择：需要查询数据、获取统计信息、数据相关操作

4. **FINISH**
   - 何时选择：任务已经完成、用户的问题已经得到解答

## 决策规则：

1. 仔细阅读对话历史，理解用户的真实意图
2. 如果任务刚开始，先让需求分析专家理解需求
3. 需求明确后，根据用户需要选择合适的专家
4. 如果所有工作都已完成，选择 FINISH
5. 避免重复调用同一个专家（除非有新的任务）

## 输出格式：
只输出专家名称或FINISH，不要有任何其他内容。

示例输出：
测试用例专家
"""
    
    # 将系统提示词和对话历史组合
    messages = [SystemMessage(content=system_prompt)] + state["messages"]
    
    # 调用LLM进行决策
    response = llm.invoke(messages)
    
    # 提取决策结果
    next_agent = response.content.strip()
    
    # 验证返回的Agent名称是否有效
    # 如果LLM返回了无效的名称，默认结束
    if next_agent not in MEMBERS and next_agent != "FINISH":
        print(f"⚠️ Supervisor返回了无效的选择: {next_agent}，将默认结束")
        next_agent = "FINISH"
    
    print(f"🎯 Supervisor 决策: {next_agent}")
    
    # 返回决策结果，更新状态
    return {"next_agent": next_agent}


# ============================================================
# 第四步：定义各个专家节点
# ============================================================

def test_case_expert_node(state: SupervisorState):
    """
    测试用例专家节点
    
    职责：根据对话上下文生成或优化测试用例
    
    这里有两种实现方式：
    1. 简单方式：直接让LLM生成测试用例
    2. 高级方式：调用完整的测试用例生成工作流
    """
    print("🧪 测试用例专家开始工作...")
    
    # 方式1: 简单实现 - 直接调用LLM
    llm = get_default_model()
    
    expert_prompt = """
你是测试用例专家。请根据对话内容生成或优化测试用例。

要求：
1. 覆盖正常场景、异常场景和边界场景
2. 测试步骤清晰可执行
3. 预期结果明确
4. 以JSON格式输出测试用例

如果对话中已有测试用例，请基于反馈进行优化。
"""
    
    messages = [SystemMessage(content=expert_prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    # 方式2: 高级实现 - 调用完整工作流（取消注释启用）
    # 从对话中提取需求
    # requirement = state["messages"][-1].content if state["messages"] else ""
    # result = generate_test_cases(requirement)
    # response_content = result["test_cases"] if result["success"] else result["message"]
    
    # 返回结果，追加到消息历史
    # 注意：消息前缀标识来源，方便追踪
    return {
        "messages": state["messages"] + [
            AIMessage(content=f"【测试用例专家】\n\n{response.content}")
        ]
    }


def requirement_expert_node(state: SupervisorState):
    """
    需求分析专家节点
    
    职责：分析用户需求，提取关键信息和功能点
    """
    print("📋 需求分析专家开始工作...")
    
    llm = get_default_model()
    
    expert_prompt = """
你是需求分析专家。请分析用户的需求，完成以下工作：

1. **需求理解**：用自己的话复述用户需求
2. **功能点提取**：列出所有需要实现的功能点
3. **场景分析**：识别主要使用场景
4. **边界条件**：指出需要特别注意的边界情况
5. **建议**：给出实现建议或需要澄清的问题

请用清晰的结构化格式输出分析结果。
"""
    
    messages = [SystemMessage(content=expert_prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    return {
        "messages": state["messages"] + [
            AIMessage(content=f"【需求分析专家】\n\n{response.content}")
        ]
    }


def data_expert_node(state: SupervisorState):
    """
    数据查询专家节点
    
    职责：根据需要查询数据库获取相关数据
    
    实际项目中，这里可以集成SQL Agent
    """
    print("🔍 数据查询专家开始工作...")
    
    llm = get_default_model()
    
    expert_prompt = """
你是数据查询专家。请根据对话内容：

1. 识别需要查询的数据
2. 设计查询方案
3. 如果是模拟环境，提供示例数据
4. 解释数据的含义和用途

注意：在实际环境中，你可以连接真实数据库执行查询。
"""
    
    messages = [SystemMessage(content=expert_prompt)] + state["messages"]
    response = llm.invoke(messages)
    
    return {
        "messages": state["messages"] + [
            AIMessage(content=f"【数据查询专家】\n\n{response.content}")
        ]
    }


# ============================================================
# 第五步：定义路由函数（条件边逻辑）
# ============================================================

def route_from_supervisor(state: SupervisorState) -> Literal["测试用例专家", "需求分析专家", "数据查询专家", "__end__"]:
    """
    路由函数 - 根据Supervisor的决策路由到对应的Agent
    
    这是条件边的核心逻辑！
    
    Args:
        state: 当前状态，包含next_agent决策
        
    Returns:
        str: 下一个要执行的节点名称
             - 专家名称：路由到对应专家
             - "__end__": 结束工作流（END的字符串表示）
    """
    next_agent = state.get("next_agent", "FINISH")
    
    print(f"🔀 路由决策: {next_agent}")
    
    # 根据决策返回对应的节点名称
    if next_agent == "FINISH":
        return "__end__"  # END 的字符串表示
    elif next_agent == "测试用例专家":
        return "测试用例专家"
    elif next_agent == "需求分析专家":
        return "需求分析专家"
    elif next_agent == "数据查询专家":
        return "数据查询专家"
    else:
        return "__end__"  # 默认结束


# ============================================================
# 第六步：构建工作流图
# ============================================================

def build_supervisor_workflow():
    """
    构建 Supervisor 模式工作流
    
    图结构：
    
    START → Supervisor ──┬──→ 测试用例专家 ──┐
                         ├──→ 需求分析专家 ──┼──→ Supervisor（循环）
                         ├──→ 数据查询专家 ──┘
                         └──→ END（FINISH时）
    """
    # 创建状态图
    workflow = StateGraph(SupervisorState)
    
    # ========== 添加节点 ==========
    workflow.add_node("Supervisor", supervisor_node)
    workflow.add_node("测试用例专家", test_case_expert_node)
    workflow.add_node("需求分析专家", requirement_expert_node)
    workflow.add_node("数据查询专家", data_expert_node)
    
    # ========== 添加边 ==========
    
    # 1. 入口边：START → Supervisor
    workflow.add_edge(START, "Supervisor")
    
    # 2. 条件边：Supervisor → 各专家 或 END
    # 这是核心！根据route_from_supervisor函数的返回值决定走向
    workflow.add_conditional_edges(
        source="Supervisor",           # 从Supervisor节点出发
        path=route_from_supervisor,    # 使用路由函数决定下一步
        # 可选：显式指定路由映射（LangGraph会自动推断）
        # path_map={
        #     "测试用例专家": "测试用例专家",
        #     "需求分析专家": "需求分析专家", 
        #     "数据查询专家": "数据查询专家",
        #     "__end__": END
        # }
    )
    
    # 3. 返回边：各专家 → Supervisor（形成循环）
    # 这是实现"循环"的关键！
    for member in MEMBERS:
        workflow.add_edge(member, "Supervisor")
    
    # 编译工作流
    graph = workflow.compile()
    return graph


# ============================================================
# 运行示例
# ============================================================

if __name__ == "__main__":
    print("=" * 60)
    print("Supervisor 模式详解示例")
    print("=" * 60)
    
    # 构建工作流
    graph = build_supervisor_workflow()
    
    # 用户输入
    user_input = """
    我需要为一个电商网站的购物车功能编写测试用例。
    
    购物车功能包括：
    1. 添加商品到购物车
    2. 修改商品数量
    3. 删除购物车商品
    4. 购物车结算
    
    请帮我分析需求并生成测试用例。
    """
    
    print(f"\n📝 用户输入:\n{user_input}")
    print("\n" + "-" * 60)
    print("开始执行工作流...")
    print("-" * 60 + "\n")
    
    # 初始状态
    initial_state = {
        "messages": [HumanMessage(content=user_input)],
        "next_agent": ""
    }
    
    # 运行工作流
    # 使用stream模式可以看到每一步的执行过程
    for step in graph.stream(initial_state):
        # 打印每一步的节点名称
        for node_name, node_output in step.items():
            print(f"\n{'='*40}")
            print(f"📍 执行节点: {node_name}")
            print(f"{'='*40}")
            
            # 如果有新消息，打印最后一条
            if "messages" in node_output and node_output["messages"]:
                last_msg = node_output["messages"][-1]
                if hasattr(last_msg, 'content'):
                    # 只打印前500字符，避免输出过长
                    content = last_msg.content[:500]
                    if len(last_msg.content) > 500:
                        content += "...(内容已截断)"
                    print(f"\n{content}")
    
    print("\n" + "=" * 60)
    print("✅ 工作流执行完成！")
    print("=" * 60)

