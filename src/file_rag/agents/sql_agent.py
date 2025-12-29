from langchain.agents import create_agent

from file_rag.core.llms import deepseek_model

agent=create_agent(
    model=deepseek_model,
    tools=[],
    system_prompt="你是AI智能助手，专门针对用户上传的图片，回答用户问题。请仔细分析图片内容并提供详细的回答。",
    name="sql_agent",
)