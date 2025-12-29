"""
AI Report 4 - 主程序入口
定义所有可用的 Agent
"""
import base64
import tempfile
import os
import logging
from typing import Dict, Any
from langchain.agents import create_agent
from langchain.agents.middleware import before_model
from langchain_core.messages import AIMessage
from langchain_pymupdf4llm import PyMuPDF4LLMLoader

from file_rag.core.llms import get_default_model, get_doubao_seed_model
from file_rag.tools.tools import get_weather

# 初始化日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 初始化模型
model = get_default_model()
image_model = get_default_model()

# 天气查询 Agent
agent = create_agent(
    model=model,
    tools=[get_weather],
    system_prompt="你是一个天气查询小助手，请根据用户输入的查询条件，返回查询结果。"
)

# Web 知识查询 Agent - 延迟加载 MCP 工具
def get_web_agent():
    """
    获取 Web 知识查询 Agent
    延迟加载 MCP 工具，避免在模块导入时就连接服务
    """
    from file_rag.tools.tools import get_zhipu_search_mcp_tools, get_mcp_server_chart_tools

    try:
        # 尝试获取 MCP 工具
        tools = get_mcp_server_chart_tools() + get_zhipu_search_mcp_tools()

        # 可选：如果 Chrome MCP 服务正在运行，也可以添加
        # from tools import get_chrome_mcp_tools
        # tools += get_chrome_mcp_tools()

    except Exception as e:
        print(f"警告：无法加载某些 MCP 工具: {e}")
        print("将使用基础工具集")
        tools = []

    return create_agent(
        model=model,
        tools=tools,
        system_prompt="你是一个知识查询小助手，请根据用户输入的查询条件，返回查询结果。"
    )

# SQL 数据库查询 Agent
# sql_agent = create_agent(
#     model=model,
#     tools=get_sql_tools(),
#     system_prompt=system_prompt,
# )

#仅在需要时才初始化 web_agent
web_agent = None

@before_model
def log_before_model(state: Dict[str, Any], config: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    处理前端上传的 PDF 文件和图片文件，提取文字和图片内容

    支持的文件类型：
    - PDF 文件：提取文字内容并分析其中的图片
    - 图片文件：直接分析图片内容

    前端发送格式：
    state["messages"][0] = HumanMessage(content=[
        {'type': 'text', 'text': '总结一下'},
        {'type': 'file', 'source_type': 'base64', 'mime_type': 'application/pdf',
         'data': 'JVBERi0xLjc...', 'metadata': {'filename': 'llm_course.pdf'}}
    ])

    或者：
    state["messages"][0] = HumanMessage(content=[
        {'type': 'text', 'text': '描述这张图片'},
        {'type': 'file', 'source_type': 'base64', 'mime_type': 'image/jpeg',
         'data': '/9j/4AAQSkZJRgABA...', 'metadata': {'filename': 'photo.jpg'}}
    ])

    参数：
        state: LangGraph 状态字典，包含 messages 字段
        config: 可选的配置字典（由 @before_model 装饰器提供）
    """
    try:
        logger.info("=" * 60)
        logger.info("开始处理上传文件")
        logger.info("=" * 60)

        # 1. 从状态中提取文件数据
        logger.info("[步骤 1] 从消息中提取文件数据...")
        messages = state.get("messages", [])
        if not messages:
            logger.warning("状态中未找到消息，将保持原消息为空并返回")
            return state

        # 查找第一个文件（PDF 或图片）
        file_data = None
        filename = None
        mime_type = None
        file_type = None  # 'pdf' 或 'image'

        for msg in messages:
            content = getattr(msg, 'content', None)
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get('type') == 'file':
                        mime = item.get('mime_type', '').lower()
                        if mime.startswith('application/pdf'):
                            file_data = item.get('data', '')
                            filename = item.get('metadata', {}).get('filename', 'document.pdf')
                            mime_type = mime
                            file_type = 'pdf'
                            break
                        elif mime.startswith('image/'):
                            file_data = item.get('data', '')
                            filename = item.get('metadata', {}).get('filename', 'image.jpg')
                            mime_type = mime
                            file_type = 'image'
                            break
                if file_data:
                    break

        if not file_data:
            logger.warning("在消息中未找到支持的文件类型，将仅对消息进行去 file 清理")

        logger.info(f"✓ 成功提取文件，文件名: {filename}, 类型: {file_type}")

        # 初始化处理结果
        extracted_text = ""
        extracted_images = []

        if file_type == 'pdf':
            # 2. 处理 PDF 文件
            logger.info("[步骤 2] 处理 PDF 文件...")
            try:
                # 解码 base64 并保存到临时文件
                pdf_binary = base64.b64decode(file_data)
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    pdf_path = tmp.name
                    tmp.write(pdf_binary)
                logger.info(f"✓ PDF 已保存到: {pdf_path}")

                # 使用 PyMuPDF4LLM 提取文字内容
                logger.info("[步骤 3] 使用 PyMuPDF4LLM 提取文字内容...")
                try:
                    loader = PyMuPDF4LLMLoader(pdf_path)
                    docs = loader.load()
                    extracted_text = "\n\n".join([doc.page_content for doc in docs])
                    logger.info(f"✓ 成功提取文字内容，长度: {len(extracted_text)} 字符")
                except Exception as e:
                    logger.error(f"PyMuPDF4LLM 提取失败: {e}")
                    extracted_text = ""

                # 提取并分析 PDF 中的图片
                logger.info("[步骤 4] 提取并分析 PDF 中的图片...")
                try:
                    import fitz  # PyMuPDF
                    multimodal_llm = get_doubao_seed_model()
                    pdf_document = fitz.open(pdf_path)

                    for page_num in range(len(pdf_document)):
                        page = pdf_document[page_num]
                        images = page.get_images()

                        if images:
                            logger.info(f"第 {page_num + 1} 页找到 {len(images)} 张图片")

                            for img_index, img in enumerate(images):
                                try:
                                    xref = img[0]
                                    pix = fitz.Pixmap(pdf_document, xref)

                                    if pix.n - pix.alpha < 4:
                                        pix = fitz.Pixmap(fitz.csRGB, pix)

                                    img_data = pix.tobytes("png")
                                    img_base64 = base64.b64encode(img_data).decode('utf-8')

                                    # 使用正确的消息格式分析图片
                                    from langchain_core.messages import HumanMessage
                                    message = HumanMessage(content=[
                                        {
                                            "type": "text",
                                            "text": "请详细描述这张图片的内容和信息。"
                                        },
                                        {
                                            "type": "image_url",
                                            "image_url": {
                                                "url": f"data:image/png;base64,{img_base64}"
                                            }
                                        }
                                    ])

                                    response = multimodal_llm.invoke([message])
                                    analysis = response.content if hasattr(response, 'content') else str(response)

                                    extracted_images.append({
                                        "page": page_num + 1,
                                        "image_index": img_index + 1,
                                        "description": f"第 {page_num + 1} 页的第 {img_index + 1} 张图片",
                                        "analysis": analysis
                                    })

                                    logger.info(f"✓ 成功分析第 {page_num + 1} 页的第 {img_index + 1} 张图片")

                                except Exception as e:
                                    logger.warning(f"处理第 {page_num + 1} 页的第 {img_index + 1} 张图片时出错: {e}")
                                    continue

                    pdf_document.close()
                except ImportError:
                    logger.warning("未安装 PyMuPDF (fitz)，无法提取图片。请运行: pip install PyMuPDF")
                except Exception as e:
                    logger.error(f"PDF 图片提取失败: {e}")

                # 清理临时文件
                try:
                    os.remove(pdf_path)
                    logger.info("[步骤 5] ✓ 已清理临时文件")
                except Exception as e:
                    logger.warning(f"清理临时文件失败: {e}")

                logger.info("=" * 60)
                logger.info("PDF 处理完成")
                logger.info("=" * 60)

            except Exception as e:
                logger.error(f"PDF 文件处理失败: {e}")
                return state

        elif file_type == 'image':
            # 2. 处理单独的图片文件
            logger.info("[步骤 2] 处理图片文件...")
            try:
                multimodal_llm = get_doubao_seed_model()

                # 使用正确的消息格式分析图片
                message = HumanMessage(content=[
                    {
                        "type": "text",
                        "text": "请详细描述这张图片的内容、文字、表格等所有可见信息。"
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime_type};base64,{file_data}"
                        }
                    }
                ])

                response = multimodal_llm.invoke([message])
                analysis = response.content if hasattr(response, 'content') else str(response)

                extracted_images.append({
                    "filename": filename,
                    "description": f"上传的图片文件: {filename}",
                    "analysis": analysis
                })

                logger.info(f"✓ 成功分析图片文件: {filename}")
                logger.info("=" * 60)
                logger.info("图片处理完成")
                logger.info("=" * 60)

            except Exception as e:
                logger.error(f"图片文件处理失败: {e}")
                return state

        # 6. 原地清洗消息内容：
        #    - 将列表型 content 转换为纯文本（拼接 text 项）
        #    - 丢弃 file/image_url 等非文本项，避免 API 解析错误
        for i, msg in enumerate(messages):
            content = getattr(msg, 'content', None)
            if isinstance(content, list):
                text_parts = []
                for item in content:
                    if isinstance(item, dict) and item.get('type') == 'text':
                        txt = item.get('text', '')
                        if isinstance(txt, str) and txt.strip():
                            text_parts.append(txt.strip())
                new_text = "\n".join(text_parts)
                # 就地替换为纯文本，避免 aggregator 追加导致的残留
                try:
                    msg.content = new_text
                except Exception:
                    # 回退：用 HumanMessage 覆盖该位置
                    messages[i] = HumanMessage(content=new_text)
            elif not isinstance(content, str):
                # 其他非常规形态，置为空文本，避免 provider 解析失败
                try:
                    msg.content = ""
                except Exception:
                    messages[i] = HumanMessage(content="")

        # 7. 附加处理完成提示（作为 AIMessage 追加到末尾）
        if file_type == 'pdf':
            processing_note = (
                f"[系统提示] 已解析上传的PDF文件（{filename or '未命名'}）。"
                f" 提取文字长度: {len(extracted_text)} 字符，"
                f"分析图片数量: {len(extracted_images)} 张。"
                f"如需基于文档回答，请参考 extracted_text 与 extracted_images 字段。"
            )
        elif file_type == 'image':
            processing_note = (
                f"[系统提示] 已分析上传的图片文件（{filename or '未命名'}）。"
                f"如需基于图片内容回答，请参考 extracted_images 字段。"
            )
        else:
            processing_note = "[系统提示] 未检测到支持的文件类型，仅处理文本内容。"

        messages.append(AIMessage(content=processing_note))

        # 8. 返回更新后的状态
        result = {
            "file_processed": True,
            "file_type": file_type,
            "filename": filename,
            "extracted_images": extracted_images
        }

        if file_type == 'pdf':
            result.update({
                "extracted_text": extracted_text,
                "pdf_processed": True
            })
        elif file_type == 'image':
            result.update({
                "image_processed": True
            })

        return result

    except Exception as e:
        logger.error(f"文件处理发生错误: {e}", exc_info=True)
        return {
            "file_processed": False,
            "file_error": str(e)
        }

image_agent = create_agent(
    model=image_model,
    middleware=[log_before_model],
    tools=[],
    system_prompt="你是一个文件处理助手，支持 PDF 文件和图片文件。当用户上传文件时，你需要根据文件内容回答问题或进行总结。对于 PDF 文件，可以参考提取的文字内容和图片分析结果；对于图片文件，可以参考图片分析结果。请基于提取的内容提供准确、详细的回答。"
)

if __name__ == "__main__":
    print("AI Report 4 - 主程序已加载")
    print("可用的 Agent:")
    print("1. agent - 天气查询助手")
    print("2. web_agent - Web 知识查询助手（需要调用 get_web_agent() 初始化）")
    print("3. sql_agent - SQL 数据库查询助手")
    print("4. test_case_graph - 测试用例生成工作流（在 test_case_generate_agent.py 中定义）")
