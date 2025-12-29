

import os
import logging
from typing import Any, Dict, List, Optional, Union

from dotenv import load_dotenv
from pydantic import AnyHttpUrl, validator, field_validator
from pydantic_settings import BaseSettings
load_dotenv()
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    应用配置类，继承自BaseSettings，用于管理系统各项配置参数
    该类会自动从环境变量中读取配置，如果未设置则使用默认值
    """

    model_config = {
        "extra": "ignore",  # 忽略额外的环境变量
        "case_sensitive": True,  # 环境变量名称大小写敏感
        "env_file": ".env"  # 环境变量文件路径
    }
    
    # API配置
    API_V1_STR: str = "/v1"  # API版本路径前缀
    SECRET_KEY: str = os.getenv("SECRET_KEY", "development_secret_key")  # 应用密钥，用于加密等安全操作
# fmt: off  MC80OmFIVnBZMlhwdTRUbGphRG1zWjg2WlVoVGN3PT06YWRjYzJmODk=

    # CORS设置 - 跨域资源共享配置
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = []  # 允许跨域访问的源列表

    @field_validator("BACKEND_CORS_ORIGINS")
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> Union[List[str], str]:
        """
        CORS origins 解析器
        
        Args:
            v: 环境变量中的CORS配置值，可以是字符串或列表形式
            
        Returns:
            解析后的CORS origins列表
            
        Raises:
            ValueError: 当输入值类型不正确时抛出异常
        """
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",")]
        elif isinstance(v, (list, str)):
            return v
        raise ValueError(v)

    # LLM配置 - 大语言模型相关配置
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")  # LLM API密钥
    LLM_API_BASE: str = os.getenv("LLM_API_BASE", "https://api.deepseek.com/v1")  # LLM API基础URL

    LLM_MODEL: str = os.getenv("LLM_MODEL", "deepseek-chat")  # 使用的LLM模型名称
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.0"))  # LLM温度参数，控制输出随机性
    LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "8192"))  # LLM最大token数限制


    # 文档处理配置 - 文件上传和处理相关配置
    SUPPORTED_FILE_TYPES: List[str] = [".pdf", ".txt", ".md", ".docx", ".doc"]  # 支持的文件类型列表
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "50"))  # 最大文件大小限制(MB)
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "uploads")  # 文件上传目录

    # PDF 多模态处理配置 - PDF文件特殊处理选项
    ENABLE_PDF_MULTIMODAL: bool = os.getenv("ENABLE_PDF_MULTIMODAL", "false").lower() == "true"  # 是否启用PDF多模态处理
    PDF_EXTRACT_IMAGES: bool = os.getenv("PDF_EXTRACT_IMAGES", "false").lower() == "true"  # 是否从PDF中提取图片
    PDF_IMAGES_INNER_FORMAT: str = os.getenv("PDF_IMAGES_INNER_FORMAT", "markdown-img")  # PDF中图片的内部格式

    # 图片解析 LLM 配置 - 专门用于图片内容解析的LLM配置
    IMAGE_PARSER_API_BASE: str = os.getenv("IMAGE_PARSER_API_BASE", "https://ark.cn-beijing.volces.com/api/v3")  # 图片解析API基础URL
    IMAGE_PARSER_API_KEY: str = os.getenv("IMAGE_PARSER_API_KEY", "fb15035a-4d78-4f40-b139-a07743ce84a3")  # 图片解析API密钥
    IMAGE_PARSER_MODEL: str = os.getenv("IMAGE_PARSER_MODEL", "doubao-seed-1-6-vision-250815")  # 图片解析使用的模型
    IMAGE_PARSER_MAX_TOKENS: int = int(os.getenv("IMAGE_PARSER_MAX_TOKENS", "8192"))  # 图片解析最大token数

    # 图片解析提示词 - 控制图片解析AI行为的系统提示词
    IMAGE_PARSER_PROMPT: str = os.getenv("IMAGE_PARSER_PROMPT", """
你是一个负责为图像检索生成摘要的助手。
1. 这些摘要将被嵌入并用于检索原始图像。
为图像提供一个多角度详细且适合检索的摘要。
2. 提取图像中的所有文本。
不要遗漏页面上的任何内容。
答案使用 Markdown 格式，无需解释性文字
开头无需使用 Markdown 分隔符 ```。
""").strip()

# noqa  MS80OmFIVnBZMlhwdTRUbGphRG1zWjg2WlVoVGN3PT06YWRjYzJmODk=

    # 日志配置 - 应用日志相关设置
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")  # 日志级别
    LOG_FILE: str = os.getenv("LOG_FILE", "agentic_rag.log")  # 日志文件名
    ENABLE_DETAILED_LOGGING: bool = os.getenv("ENABLE_DETAILED_LOGGING", "true").lower() == "true"  # 是否启用详细日志

    # 移除 Config 类，改用 model_config

    def validate_configuration(self) -> List[str]:
        """
        验证配置的有效性，检查必要配置项是否已设置

        Returns:
            配置问题列表，空列表表示配置正常
        """
        issues = []

        # 检查必需的API密钥
        if not self.LLM_API_KEY:
            issues.append("DEEPSEEK_API_KEY is required for DeepSeek models")

        if not self.IMAGE_PARSER_API_KEY:
            issues.append("IMAGE_PARSER_API_KEY is required for image processing")

        return issues

    def get_safe_config(self) -> Dict[str, Any]:
        """
        获取安全的配置信息（隐藏敏感信息），防止密钥泄露

        Returns:
            安全的配置字典，敏感信息已被部分遮蔽
        """
        config = self.dict()

        # 隐藏敏感信息
        sensitive_keys = [
            "DEEPSEEK_API_KEY", "IMAGE_PARSER_API_KEY", "SECRET_KEY"
        ]
# fmt: off  Mi80OmFIVnBZMlhwdTRUbGphRG1zWjg2WlVoVGN3PT06YWRjYzJmODk=

        for key in sensitive_keys:
            if key in config and config[key]:
                config[key] = "***" + config[key][-4:] if len(config[key]) > 4 else "***"

        return config
# pragma: no cover  My80OmFIVnBZMlhwdTRUbGphRG1zWjg2WlVoVGN3PT06YWRjYzJmODk=


def create_settings() -> Settings:
    """
    创建并验证设置
    
    Returns:
        初始化后的Settings实例
    """
    settings = Settings()

    # 验证配置
    issues = settings.validate_configuration()
    if issues:
        logger.warning("Configuration issues found:")
        for issue in issues:
            logger.warning(f"  - {issue}")

    return settings

# 该代码会自动执行，并且只会执行一次（单例设计模式）
settings = create_settings()