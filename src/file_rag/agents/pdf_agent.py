

from langchain.agents import create_agent
from file_rag.core.llms import deepseek_model
from testcase_generate.supervisor_workflow import SupervisorState
from testcase_generate.test_case_generate_agent import build_workflow

# type: ignore  MC8yOmFIVnBZMlhwdTRUbGphRG1zWjg2ZDJ4UFRnPT06MThlNjFkZmI=

# 根据需求的复杂度增加 中间件、工具等内容
agent = create_agent(
    model=deepseek_model,
    tools=[build_workflow],
    system_prompt="你擅长基于用户提供的上下文信息回答用户问题。",
    name="chat_agent",
)