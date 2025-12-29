"""
文件集成的测试用例生成 Supervisor 工作流

该模块扩展现有的 supervisor_workflow.py，增加文件处理能力，
实现从上传文件到测试用例生成的完整自动化流程。

主要改进：
1. 集成文件检测和解析功能
2. 自动识别文件类型并调用相应的处理引擎
3. 将解析后的内容传递给需求分析专家
4. 保持与现有 supervisor 工作流的兼容性
"""
from __future__ import annotations

import asyncio
import logging
from typing import Dict, Any, List

from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, START, END

from testcase_generate.supervisor_workflow import (
    SupervisorState,
    build_report_md,
    run_supervisor_pipeline
)
from testcase_generate.file_integrated_agent import generate_test_cases_from_file

logger = logging.getLogger(__name__)

class FileIntegratedSupervisorState(SupervisorState):
    """文件集成的 Supervisor 状态，扩展原有状态"""
    file_processed: bool = False  # 是否已处理文件
    file_type: str = ""       # 文件类型
    file_content: str = ""     # 解析后的文件内容

async def file_processing_node(state: FileIntegratedSupervisorState) -> FileIntegratedSupervisorState:
    """文件处理节点 - 处理上传的文件并提取内容"""
    try:
        messages = state.get("messages", [])
        
        # 检查是否包含文件
        has_file = False
        for msg in messages:
            if hasattr(msg, 'content') and isinstance(msg.content, list):
                for item in msg.content:
                    if isinstance(item, dict) and item.get('type') == 'file':
                        has_file = True
                        break
                if has_file:
                    break
        
        if not has_file:
            # 没有文件，直接进入原有流程
            return {
                "file_processed": True,
                "file_type": "text",
                "file_content": state.get("requirement_text", ""),
                "messages": messages
            }
        
        # 调用文件集成智能体处理文件
        result = await generate_test_cases_from_file(messages)
        
        if result.get("success"):
            file_content = result.get("file_content", "")
            file_type = result.get("file_type", "text")
            requirement_analysis = result.get("requirement_analysis", {})
            
            logger.info(f"文件处理成功，类型: {file_type}, 内容长度: {len(file_content)}")
            
            # 构建处理结果消息
            process_message = AIMessage(content=(
                f"【文件处理专家】已成功处理 {file_type} 文件。\n"
                f"提取内容长度: {len(file_content)} 字符\n"
                f"识别功能点数量: {len(requirement_analysis.get('features', []))}"
            ))
            
            return {
                "file_processed": True,
                "file_type": file_type,
                "file_content": file_content,
                "requirement_text": file_content,  # 将文件内容作为需求文本
                "analysis": requirement_analysis,      # 直接设置分析结果
                "messages": messages + [process_message]
            }
        else:
            # 文件处理失败
            error_message = result.get("error_message", "文件处理失败")
            error_msg = AIMessage(content=f"【文件处理专家】{error_message}")
            
            return {
                "file_processed": False,
                "file_type": "",
                "file_content": "",
                "messages": messages + [error_msg]
            }
            
    except Exception as e:
        logger.error(f"文件处理节点错误: {e}")
        error_msg = AIMessage(content=f"【文件处理专家】处理文件时出现异常: {str(e)}")
        return {
            "file_processed": False,
            "file_type": "",
            "file_content": "",
            "messages": state.get("messages", []) + [error_msg]
        }

def enhanced_supervisor_node(state: FileIntegratedSupervisorState) -> FileIntegratedSupervisorState:
    """增强的 Supervisor 决策节点，集成文件处理逻辑"""
    # 首先检查是否需要处理文件
    if not state.get("file_processed", False):
        return {"next_agent": "文件处理专家"}
    
    # 然后执行原有的 supervisor 逻辑
    turns = (state.get("turns") or 0) + 1
    MAX_TURNS = 12
    if turns >= MAX_TURNS:
        return {"next_agent": "FINISH", "turns": turns}
    
    # 1) 需求分析（如果还没有分析结果）
    if not state.get("analysis"):
        return {"next_agent": "需求分析专家", "turns": turns}
    
    # 2) 生成测试用例
    if not state.get("test_cases"):
        return {"next_agent": "测试用例专家", "turns": turns}
    
    # 3) 数据查询（可选）
    if state.get("data_query_prompt") and not state.get("data_query_result"):
        return {"next_agent": "数据查询专家", "turns": turns}
    
    # 4) 已完成
    return {"next_agent": "FINISH", "turns": turns}

def enhanced_requirement_expert_node(state: FileIntegratedSupervisorState) -> FileIntegratedSupervisorState:
    """增强的需求分析专家节点，优先使用已有的分析结果"""
    # 如果已经有分析结果（来自文件处理），直接使用
    if state.get("analysis"):
        analysis = state.get("analysis", {})
        msg = AIMessage(content=(
            "【需求分析专家】已有分析结果（来自文件处理）。\n"
            f"摘要：{analysis.get('summary','')[:200]}...\n"
            f"功能点数量：{len(analysis.get('features', []))}"
        ))
        return {"messages": state["messages"] + [msg]}
    
    # 否则调用原有的需求分析逻辑
    from testcase_generate.supervisor_workflow import requirement_expert_node
    return requirement_expert_node(state)

def route_from_enhanced_supervisor(state: FileIntegratedSupervisorState) -> str:
    """增强的路由函数，包含文件处理专家"""
    nxt = state.get("next_agent", "FINISH")
    
    if nxt == "FINISH":
        return "__end__"
    
    # 包含文件处理专家
    members = ["文件处理专家", "需求分析专家", "测试用例专家", "数据查询专家"]
    if nxt in members:
        return nxt
    
    return "__end__"

async def build_enhanced_workflow():
    """构建增强的工作流图，包含文件处理能力"""
    from testcase_generate.supervisor_workflow import (
        test_case_expert_node, 
        data_expert_node,
        MEMBERS
    )
    
    g = StateGraph(FileIntegratedSupervisorState)
    
    # 添加节点
    g.add_node("Enhanced_Supervisor", enhanced_supervisor_node)
    g.add_node("文件处理专家", file_processing_node)
    g.add_node("需求分析专家", enhanced_requirement_expert_node)
    g.add_node("测试用例专家", test_case_expert_node)
    g.add_node("数据查询专家", data_expert_node)
    
    # 添加边
    g.add_edge(START, "Enhanced_Supervisor")
    
    # 使用增强的路由
    g.add_conditional_edges(
        source="Enhanced_Supervisor",
        path=route_from_enhanced_supervisor,
        path_map={
            "文件处理专家": "文件处理专家",
            "需求分析专家": "需求分析专家",
            "测试用例专家": "测试用例专家",
            "数据查询专家": "数据查询专家",
            "__end__": END,
        },
    )
    
    # 所有专家节点都返回到 Supervisor
    enhanced_members = ["文件处理专家", "需求分析专家", "测试用例专家", "数据查询专家"]
    for m in enhanced_members:
        g.add_edge(m, "Enhanced_Supervisor")
    
    return g.compile()

async def run_file_integrated_pipeline(
    messages: List[Any], 
    data_query_prompt: str | None = None
) -> Dict[str, Any]:
    """运行文件集成的完整管道
    
    Args:
        messages: 包含可能文件上传的消息列表
        data_query_prompt: 可选的数据查询提示
        
    Returns:
        完整的处理结果，包含文件处理、需求分析、测试用例生成等所有环节
    """
    # 提取需求文本（如果没有文件，则从消息中提取）
    requirement_text = ""
    for msg in messages:
        if hasattr(msg, 'content'):
            if isinstance(msg.content, str):
                requirement_text = msg.content
                break
            elif isinstance(msg.content, list):
                text_parts = []
                for item in msg.content:
                    if isinstance(item, dict) and item.get('type') == 'text':
                        text_parts.append(item.get('text', ''))
                requirement_text = '\n'.join(text_parts)
                break
    
    # 构建初始状态
    init_state = {
        "messages": messages,
        "next_agent": "",
        "requirement_text": requirement_text,
        "analysis": None,
        "test_cases": None,
        "data_query_prompt": data_query_prompt,
        "data_query_result": None,
        "report_md": None,
        "file_processed": False,
        "file_type": "",
        "file_content": "",
    }
    
    # 构建并运行工作流
    graph = await build_enhanced_workflow()
    final_state = graph.invoke(init_state, config={"recursion_limit": 60})
    
    # 生成报告
    report = build_report_md(final_state)
    final_state["report_md"] = report
    
    return {
        "analysis": final_state.get("analysis"),
        "test_cases": final_state.get("test_cases"),
        "data_query_result": final_state.get("data_query_result"),
        "report_md": report,
        "messages_count": len(final_state.get("messages", [])),
        "file_processed": final_state.get("file_processed", False),
        "file_type": final_state.get("file_type", ""),
        "file_content": final_state.get("file_content", ""),
    }
