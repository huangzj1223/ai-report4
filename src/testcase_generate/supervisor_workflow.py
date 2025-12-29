"""
Supervisor 模式工作流

目标：
- 接收需求文本
- 以 Supervisor（主管）协调多个专家 Agent 完成：
  1) 需求分析（requirements_analyze_agent.py）
  2) 测试用例生成（test_case_generate_agent.py）
  3) （可选）数据查询专家（占位示例）
- 生成结构化结果与 Markdown 报告

特点：
- 使用 LangGraph StateGraph 构建 Supervisor 循环
- 具备容错与默认路由逻辑，避免死循环
- 关键节点、状态与路由均有中文注释
"""
from __future__ import annotations

import datetime
from typing import Dict, Any

from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from src.file_rag.core.llms import deepseek_model
from src.testcase_generate.requirements_analyze_agent import analyze_requirements
from src.testcase_generate.test_case_generate_agent import generate_test_cases
from src.file_rag.tools.sql_tools import get_sql_tools, system_prompt as SQL_SYSTEM_PROMPT


class SupervisorState(MessagesState):
    """Supervisor 模式的状态

    字段说明：
    - messages: 对话历史，继承自 MessagesState
    - next_agent: Supervisor 的路由决策
    - requirement_text: 输入的需求原文（从上传文件解析而来）
    - analysis: 需求分析结果（dict）
    - test_cases: 生成的测试用例（JSON 字符串）
    - test_cases_ready: 测试用例JSON是否校验通过（用于避免反复生成失败导致循环）
    - data_query_prompt: 触发数据专家时可选的查询意图/问题
    - data_query_result: 数据专家返回的结论/结果文本
    - turns: 当前循环轮次（防止无限循环）
    - report_md: 生成的 Markdown 报告
    """
    next_agent: str
    requirement_text: str
    analysis: Dict[str, Any] | None
    test_cases: str | None
    data_query_prompt: str | None
    data_query_result: str | None
    turns: int | None
    report_md: str | None


# 所有可用的专家（节点名称）
MEMBERS = ["需求分析专家", "测试用例专家", "数据查询专家"]


def supervisor_node(state: SupervisorState):
    """Supervisor 决策节点（确定性收敛 + 回合上限）

    明确阶段推进，杜绝无限循环，并设置最大回合数上限：
    1) 没有 analysis → 需求分析专家
    2) 有 analysis 但没有 test_cases → 测试用例专家
    3) 两者都有，且有 data_query_prompt 且尚未产生 data_query_result → 数据查询专家（仅一次）
    4) 否则 → FINISH
    额外：若回合数（turns）超过上限，则强制 FINISH。
    """
    # 回合计数（用于防止意外循环）
    turns = (state.get("turns") or 0) + 1
    MAX_TURNS = 12
    if turns >= MAX_TURNS:
        return {"next_agent": "FINISH", "turns": turns}

    # 1) 需求分析
    if not state.get("analysis"):
        return {"next_agent": "需求分析专家", "turns": turns}

    # 2) 生成测试用例
    if not state.get("test_cases"):
        return {"next_agent": "测试用例专家", "turns": turns}

    # 3) 数据查询（仅一次）
    if state.get("data_query_prompt") and not state.get("data_query_result"):
        return {"next_agent": "数据查询专家", "turns": turns}

    # 4) 已完成 → 结束
    return {"next_agent": "FINISH", "turns": turns}


def requirement_expert_node(state: SupervisorState):
    """需求分析专家节点 - 调用 requirements_analyze_agent.analyze_requirements"""
    text = state.get("requirement_text", "")
    result = analyze_requirements(text)

    msg = AIMessage(content=(
        "【需求分析专家】已完成需求分析。\n"
        f"摘要：{result.get('summary','')[:200]}...\n"
        f"功能点数量：{len(result.get('features', []))}"
    ))
    return {"messages": state["messages"] + [msg], "analysis": result}


def test_case_expert_node(state: SupervisorState):
    """测试用例专家节点 - 调用 test_case_generate_agent.generate_test_cases"""
    analysis = state.get("analysis") or {}
    # 将分析摘要和功能点拼接为测试用例生成的输入
    summary = analysis.get("summary", "")
    features = analysis.get("features", [])
    features_text = "\n".join([f"- {f.get('name','')}: {f.get('desc','')}" for f in features])
    requirement_for_test = f"需求摘要：\n{summary}\n\n功能点：\n{features_text}"

    result = generate_test_cases(requirement=requirement_for_test)
    test_cases = result.get("test_cases", "") if result.get("success") else result.get("message", "生成失败")

    msg = AIMessage(content=(
        "【测试用例专家】已生成测试用例（JSON）。如需保存为Excel，请在前端提供下载逻辑。"
    ))
    return {"messages": state["messages"] + [msg], "test_cases": test_cases}


def data_expert_node(state: SupervisorState):
    """数据查询专家节点

    对接 sql_agent（MySQL 工具链）：
    - 基于 SQLDatabaseToolkit 的工具集合，自动完成表结构查看与查询
    - 可从 state.data_query_prompt 接收上游指定的查询意图
    - 若未指定，则基于 analysis 生成一个通用的数据核查指令
    """
    llm = deepseek_model

    # 构建 SQL ReAct Agent（具备工具调用能力）
    try:
        sql_tools = get_sql_tools()  # 来自 sql_tools.py，已内置连接与系统提示
        sql_agent = create_react_agent(
            model=llm,
            tools=sql_tools,
            state_modifier=SystemMessage(content=SQL_SYSTEM_PROMPT),  # 将系统提示注入 Agent
        )
    except Exception as e:
        msg = AIMessage(content=f"【数据查询专家】初始化失败：{e}")
        return {"messages": state["messages"] + [msg], "data_query_result": f"初始化失败：{e}"}

    # 准备查询意图
    data_prompt = state.get("data_query_prompt")
    if not data_prompt:
        analysis = state.get("analysis") or {}
        feat_list = "、".join([f.get("name", "") for f in analysis.get("features", [])][:5])
        data_prompt = (
            "请先查看数据库中的表结构（不要跳过），再尝试给出与需求相关的2~3条示例查询，并解释其意义。\n"
            f"需求要点：{analysis.get('summary','')[:200]}\n"
            f"涉及功能：{feat_list or '（未识别功能点）'}\n"
            "注意：避免全表扫描或SELECT *，优先限制返回条数，并给出可改造为图表的数据列建议。"
        )

    # 调用 Agent 执行
    try:
        result = sql_agent.invoke({
            "messages": [HumanMessage(content=data_prompt)]
        })
        # 从返回中取最后一条消息内容作为结果
        content = ""
        msgs = result.get("messages") if isinstance(result, dict) else None
        if msgs:
            last = msgs[-1]
            content = getattr(last, "content", "")
        if not content:
            content = str(result)
        msg = AIMessage(content=f"【数据查询专家】执行完成。\n\n{content}")
        return {"messages": state["messages"] + [msg], "data_query_result": content}
    except Exception as e:
        msg = AIMessage(content=f"【数据查询专家】执行失败：{e}")
        return {"messages": state["messages"] + [msg], "data_query_result": f"执行失败：{e}"}


def route_from_supervisor(state: SupervisorState):
    """条件路由：根据 supervisor_node 的 next_agent 决定走向。
    返回具体节点名或 "__end__" 字符串，配合 path_map 结束图（兼容低版本 LangGraph）。"""
    nxt = state.get("next_agent", "FINISH")
    if nxt == "FINISH":
        return "__end__"
    if nxt in MEMBERS:
        return nxt  # 对应的专家节点名
    return "__end__"


def build_workflow():
    """构建并编译 Supervisor 工作流图"""
    g = StateGraph(SupervisorState)
    g.add_node("Supervisor", supervisor_node)
    g.add_node("需求分析专家", requirement_expert_node)
    g.add_node("测试用例专家", test_case_expert_node)
    g.add_node("数据查询专家", data_expert_node)

    g.add_edge(START, "Supervisor")
    # 使用 path_map 显式将 "__end__" 映射到 END，避免旧版 LangGraph 无法自动结束导致的循环
    g.add_conditional_edges(
        source="Supervisor",
        path=route_from_supervisor,
        path_map={
            "需求分析专家": "需求分析专家",
            "测试用例专家": "测试用例专家",
            "数据查询专家": "数据查询专家",
            "__end__": END,
        },
    )
    for m in MEMBERS:
        g.add_edge(m, "Supervisor")

    return g.compile()


def build_report_md(state: SupervisorState) -> str:
    """将结果拼装为 Markdown 报告，便于前端展示或下载"""
    analysis = state.get("analysis") or {}
    test_cases = state.get("test_cases") or "[]"
    data_query_result = state.get("data_query_result") or ""
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    md = [
        f"# 需求到测试用例报告\n\n生成时间：{ts}\n",
        "## 一、需求摘要\n",
        (analysis.get("summary", "(无)") or "(无)") + "\n\n",
        "## 二、模块与功能\n",
        "### 模块\n",
        "\n".join([f"- {m}" for m in analysis.get("modules", [])]) + "\n\n",
        "### 主要功能\n",
        "\n".join([f"- {f.get('name','')}: {f.get('desc','')}" for f in analysis.get("features", [])]) + "\n\n",
        "## 三、场景与约束\n",
        "### 使用场景\n",
        "\n".join([f"- {s}" for s in analysis.get("scenarios", [])]) + "\n\n",
        "### 约束\n",
        "\n".join([f"- {c}" for c in analysis.get("constraints", [])]) + "\n\n",
        "### 风险\n",
        "\n".join([f"- {r}" for r in analysis.get("risks", [])]) + "\n\n",
        "### 待澄清问题\n",
        "\n".join([f"- {q}" for q in analysis.get("questions", [])]) + "\n\n",
        "## 四、测试用例（JSON）\n",
        "```json\n" + (test_cases or "[]") + "\n```\n\n",
    ]
    if data_query_result:
        md.extend([
            "## 五、数据查询结论\n\n",
            data_query_result + "\n",
        ])
    return "".join(md)


def run_supervisor_pipeline(requirement_text: str, data_query_prompt: str | None = None) -> Dict[str, Any]:
    """对外暴露的便捷函数：运行 Supervisor 工作流并返回结果

    Args:
        requirement_text: 需求文档纯文本
        data_query_prompt: 可选，显式的数据查询意图/问题。提供后将按需触发“数据查询专家”。
    """
    graph = build_workflow()
    init = {
        "messages": [HumanMessage(content="开始需求到测试用例的处理流程")],
        "next_agent": "",
        "requirement_text": requirement_text,
        "analysis": None,
        "test_cases": None,
        "data_query_prompt": data_query_prompt,
        "data_query_result": None,
        "report_md": None,
    }

    # 运行直到结束（提高递归上限，避免正常分支循环触发默认 25 次上限）
    final_state = graph.invoke(init, config={"recursion_limit": 60})
    report = build_report_md(final_state)

    final_state["report_md"] = report
    return {
        "analysis": final_state.get("analysis"),
        "test_cases": final_state.get("test_cases"),
        "data_query_result": final_state.get("data_query_result"),
        "report_md": report,
        "messages_count": len(final_state.get("messages", []))
    }

