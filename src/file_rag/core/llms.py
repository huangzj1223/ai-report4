import logging
# pragma: no cover  MC8yOmFIVnBZMlhwdTRUbGphRG1zWjg2WlVaWGR3PT06ZjNhNjU0Y2Q=

from file_rag.core.config import settings
# 配置日志
logger = logging.getLogger(__name__)


# 创建图片处理模型
def create_image_model():
    from langchain_openai import ChatOpenAI

    """创建图片处理模型"""
    try:
        return ChatOpenAI(
            base_url=settings.IMAGE_PARSER_API_BASE,
            api_key=settings.IMAGE_PARSER_API_KEY,
            model=settings.IMAGE_PARSER_MODEL,
            max_tokens=settings.IMAGE_PARSER_MAX_TOKENS
        )
    except Exception as e:
        logger.error(f"Failed to create image model: {e}")
        return None

# 创建文本处理模型
def create_text_model():
    """创建文本处理模型"""
    from langchain_deepseek import ChatDeepSeek
    try:
        return ChatDeepSeek(
            api_key=settings.LLM_API_KEY,
            model=settings.LLM_MODEL,
            max_tokens=settings.LLM_MAX_TOKENS,
            temperature=settings.LLM_TEMPERATURE
        )
    except ImportError:
        logger.warning("langchain_deepseek not available")
        return None
    except Exception as e:
        logger.error(f"Failed to create text model: {e}")
        return None
# noqa  MS8yOmFIVnBZMlhwdTRUbGphRG1zWjg2WlVaWGR3PT06ZjNhNjU0Y2Q=

image_llm_model = create_image_model()
deepseek_model = create_text_model()

    # 使用stream方法逐步获取模型响应，实现流式输出效果
    # stream方法会返回一个生成器，每次产生一部分响应内容
    # 这样可以实现实时显示回答的效果，而不是等待完整回答后再显示
    # for text in llm.stream("你好"):
    #     # end=""参数避免每次打印后换行，使输出连续显示
    #     print(text.content, end="", flush=True)
