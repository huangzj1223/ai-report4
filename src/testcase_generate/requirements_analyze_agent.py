"""
需求分析专家 Agent

职责：
- 读取并理解需求文档文本
- 提取模块、功能点、场景、约束、风险与待澄清问题
- 输出结构化 JSON，便于后续下游 Agent 使用

使用：
from requirements_analyze_agent import analyze_requirements
result = analyze_requirements(text)
"""
from __future__ import annotations

import json
from typing import Any, Dict

from langchain_core.messages import HumanMessage, SystemMessage
from src.file_rag.core.llms import deepseek_model


def analyze_requirements(requirement_text: str) -> Dict[str, Any]:
    """
    对需求文本进行结构化需求分析。

    Args:
        requirement_text: 需求文档提取的纯文本

    Returns:
        一个包含结构化分析结果的字典：
        {
          "summary": "需求摘要",
          "modules": ["模块1", "模块2"],
          "features": [{"name": "功能A", "desc": "..."}, ...],
          "scenarios": ["场景1", ...],
          "constraints": ["约束1", ...],
          "risks": ["风险1", ...],
          "questions": ["待澄清问题1", ...]
        }
    """
    llm = deepseek_model

    system = SystemMessage(content=(
        "你是资深的需求分析专家，需要将输入的需求文本转为结构化JSON。"
        "严格输出 JSON，不要任何多余说明。键包含："
        "summary, modules, features, scenarios, constraints, risks, questions。"
        "features 为对象数组，包含 name, desc 两个字段。"
    ))

    user = HumanMessage(content=(
        "请分析以下需求文本并输出结构化JSON：\n\n" + requirement_text
    ))

    resp = llm.invoke([system, user])
    content = resp.content if hasattr(resp, "content") else str(resp)

    # 容错：尝试从内容中提取第一个 JSON 对象
    try:
        data = json.loads(content)
    except Exception:
        import re
        m = re.search(r"\{[\s\S]*\}", content)
        if not m:
            # 回退：构造最小结构
            return {
                "summary": content[:500],
                "modules": [],
                "features": [],
                "scenarios": [],
                "constraints": [],
                "risks": [],
                "questions": []
            }
        try:
            data = json.loads(m.group(0))
        except Exception:
            return {
                "summary": content[:500],
                "modules": [],
                "features": [],
                "scenarios": [],
                "constraints": [],
                "risks": [],
                "questions": []
            }

    # 兜底字段
    data.setdefault("summary", "")
    data.setdefault("modules", [])
    data.setdefault("features", [])
    data.setdefault("scenarios", [])
    data.setdefault("constraints", [])
    data.setdefault("risks", [])
    data.setdefault("questions", [])
    return data

