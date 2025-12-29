"""
文件集成的测试用例生成智能体

该模块将文件处理引擎与测试用例生成流程集成，
实现从上传文件到测试用例的完整自动化流程。

功能流程：
1. 检测上传文件类型（PDF、图片、文本等）
2. 调用 file_rag 引擎解析文件内容
3. 将解析后的内容传递给需求分析专家
4. 基于分析结果生成测试用例
5. 返回完整的处理结果

重要约束：不修改 file_rag 目录下的任何现有代码
"""
from __future__ import annotations
import asyncio
import logging
from typing import Dict, Any, List, Optional
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState

# 导入现有的文件处理引擎
from src.file_rag.engines.file_chat_engine import FileChatEngine, FileChatEngineFactory
from src.file_rag.processors.pdf_processor import PDFProcessor
from src.file_rag.core.llms import create_llm_model

# 导入现有的测试用例生成组件
from testcase_generate.requirements_analyze_agent import analyze_requirements
from testcase_generate.test_case_generate_agent import generate_test_cases
from file_rag.tools.tools import save_test_cases_to_excel

logger = logging.getLogger(__name__)

class FileIntegratedState(MessagesState):
    """文件集成测试用例生成的状态类"""
    # 文件处理相关
    file_type: str = "text"  # 检测到的文件类型
    file_content: str = ""   # 解析后的文件内容
    original_messages: List[Any] = []  # 原始消息（包含文件）
    
    # 需求分析相关
    requirement_analysis: Dict[str, Any] = {}
    
    # 测试用例生成相关
    test_cases: str = ""
    test_cases_json: List[Dict[str, Any]] = []
    
    # 流程控制
    current_step: str = "start"
    error_message: str = ""

class FileIntegratedTestCaseAgent:
    """文件集成的测试用例生成智能体"""
    
    def __init__(self):
        self.file_chat_engine = None
        self.pdf_processor = None
        self.llm = None
        self._initialized = False
    
    async def initialize(self):
        """异步初始化所有组件"""
        if self._initialized:
            return
        
        try:
            # 初始化文件聊天引擎
            self.file_chat_engine = await FileChatEngineFactory.create_engine()
            
            # 初始化PDF处理器
            self.pdf_processor = PDFProcessor(enable_cache=True)
            
            # 初始化LLM
            self.llm = create_llm_model()
            
            self._initialized = True
            logger.info("File integrated test case agent initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize file integrated test case agent: {e}")
            raise
    
    def detect_file_type(self, messages: List[Any]) -> str:
        """检测消息中的文件类型"""
        for message in messages:
            if hasattr(message, 'content') and isinstance(message.content, list):
                for item in message.content:
                    if isinstance(item, dict):
                        # 检测PDF文件
                        if (item.get('type') == 'file' and 
                            item.get('mime_type', '').startswith('application/pdf')):
                            return 'pdf'
                        
                        # 检测图片文件
                        elif (item.get('type') == 'file' and 
                              item.get('mime_type', '').startswith('image/')):
                            return 'image'
                        
                        # 检测文本文件
                        elif (item.get('type') == 'file' and 
                              item.get('mime_type', '') in ['text/plain', 'text/markdown']):
                            return 'text'
        return 'text'
    
    def extract_file_content(self, messages: List[Any], file_type: str) -> str:
        """从消息中提取文件内容"""
        if file_type == 'text':
            # 对于文本文件，直接提取文本内容
            for message in messages:
                if hasattr(message, 'content'):
                    if isinstance(message.content, list):
                        text_parts = []
                        for item in message.content:
                            if isinstance(item, dict) and item.get('type') == 'text':
                                text_parts.append(item.get('text', ''))
                            elif isinstance(item, dict) and item.get('type') == 'file':
                                # 如果是文本文件，尝试获取文件内容
                                file_data = item.get('data', '')
                                if file_data:
                                    import base64
                                    try:
                                        decoded_content = base64.b64decode(file_data).decode('utf-8')
                                        text_parts.append(decoded_content)
                                    except Exception as e:
                                        logger.warning(f"Failed to decode text file: {e}")
                        return '\n'.join(text_parts)
                    elif isinstance(message.content, str):
                        return message.content
            return ""
        
        else:
            # 对于PDF和图片，使用文件聊天引擎处理
            try:
                # 构建适合文件引擎的消息格式
                processed_messages = []
                for msg in messages:
                    if hasattr(msg, 'content'):
                        if isinstance(msg.content, list):
                            # 保持原始格式
                            processed_messages.append(msg)
                        else:
                            # 转换为列表格式
                            processed_messages.append(HumanMessage(content=[
                                {'type': 'text', 'text': str(msg.content)}
                            ]))
                    else:
                        processed_messages.append(msg)
                
                # 调用文件聊天引擎
                result = self.file_chat_engine.graph.invoke({
                    "messages": processed_messages,
                    "file_type": file_type
                })
                
                # 从返回结果中提取内容
                response_messages = result.get("messages", [])
                if response_messages:
                    # 获取最后一条AI消息的内容
                    last_message = response_messages[-1]
                    if hasattr(last_message, 'content'):
                        return last_message.content
                
                return "文件处理完成，但未能提取到具体内容"
                
            except Exception as e:
                logger.error(f"Error processing {file_type} file: {e}")
                return f"文件处理失败: {str(e)}"

    async def process_file_node(self, state: FileIntegratedState) -> FileIntegratedState:
        """文件处理节点 - 检测文件类型并解析内容"""
        try:
            messages = state.get("original_messages", [])

            # 检测文件类型
            file_type = self.detect_file_type(messages)
            logger.info(f"检测到文件类型: {file_type}")

            # 提取文件内容
            file_content = self.extract_file_content(messages, file_type)
            logger.info(f"文件内容长度: {len(file_content)} 字符")

            return {
                "file_type": file_type,
                "file_content": file_content,
                "current_step": "requirement_analysis",
                "original_messages": messages
            }

        except Exception as e:
            logger.error(f"文件处理节点错误: {e}")
            return {
                "error_message": f"文件处理失败: {str(e)}",
                "current_step": "error"
            }

    async def requirement_analysis_node(self, state: FileIntegratedState) -> FileIntegratedState:
        """需求分析节点 - 分析解析后的文件内容"""
        try:
            file_content = state.get("file_content", "")
            if not file_content:
                return {
                    "error_message": "文件内容为空，无法进行需求分析",
                    "current_step": "error"
                }

            # 调用需求分析专家
            analysis = analyze_requirements(file_content)
            logger.info(f"需求分析完成，功能点数量: {len(analysis.get('features', []))}")

            return {
                "requirement_analysis": analysis,
                "current_step": "test_case_generation"
            }

        except Exception as e:
            logger.error(f"需求分析节点错误: {e}")
            return {
                "error_message": f"需求分析失败: {str(e)}",
                "current_step": "error"
            }

    async def test_case_generation_node(self, state: FileIntegratedState) -> FileIntegratedState:
        """测试用例生成节点 - 基于需求分析结果生成测试用例"""
        try:
            analysis = state.get("requirement_analysis", {})
            if not analysis:
                return {
                    "error_message": "需求分析结果为空，无法生成测试用例",
                    "current_step": "error"
                }

            # 构建测试用例生成的需求描述
            summary = analysis.get("summary", "")
            features = analysis.get("features", [])
            features_text = "\n".join([f"- {f.get('name','')}: {f.get('desc','')}" for f in features])
            requirement_for_test = f"需求摘要：\n{summary}\n\n功能点：\n{features_text}"

            # 调用测试用例生成专家
            result = generate_test_cases(requirement=requirement_for_test)

            if result.get("success"):
                test_cases = result.get("test_cases", "")
                logger.info(f"测试用例生成完成，评审次数: {result.get('review_count', 0)}")

                # 尝试解析JSON格式的测试用例
                test_cases_json = []
                try:
                    import json
                    import re
                    # 提取JSON数组
                    json_match = re.search(r'\[[\s\S]*\]', test_cases)
                    if json_match:
                        json_str = json_match.group(0)
                        test_cases_json = json.loads(json_str)
                except Exception as e:
                    logger.warning(f"解析测试用例JSON失败: {e}")

                return {
                    "test_cases": test_cases,
                    "test_cases_json": test_cases_json,
                    "current_step": "completion"
                }
            else:
                return {
                    "error_message": f"测试用例生成失败: {result.get('message', '未知错误')}",
                    "current_step": "error"
                }

        except Exception as e:
            logger.error(f"测试用例生成节点错误: {e}")
            return {
                "error_message": f"测试用例生成失败: {str(e)}",
                "current_step": "error"
            }

    async def save_results_node(self, state: FileIntegratedState) -> FileIntegratedState:
        """保存结果节点 - 将测试用例保存到Excel文件"""
        try:
            test_cases_json = state.get("test_cases_json", [])
            if not test_cases_json:
                return {
                    "error_message": "没有有效的测试用例数据可以保存",
                    "current_step": "error"
                }

            # 生成文件名（包含时间戳）
            import datetime
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"test_cases_from_file_{timestamp}.xlsx"

            # 保存到Excel文件
            save_result = save_test_cases_to_excel(test_cases_json, output_file)
            logger.info(f"测试用例已保存: {save_result}")

            # 添加保存结果消息
            return {
                "current_step": "completed",
                "messages": state.get("messages", []) + [
                    AIMessage(content=f"测试用例已成功生成并保存到文件: {output_file}\n\n{save_result}")
                ]
            }

        except Exception as e:
            logger.error(f"保存结果节点错误: {e}")
            return {
                "error_message": f"保存结果失败: {str(e)}",
                "current_step": "error"
            }

    def error_handling_node(self, state: FileIntegratedState) -> FileIntegratedState:
        """错误处理节点"""
        error_message = state.get("error_message", "未知错误")
        logger.error(f"流程出错: {error_message}")

        return {
            "messages": state.get("messages", []) + [
                AIMessage(content=f"处理过程中出现错误: {error_message}")
            ],
            "current_step": "completed"
        }

    def route_decision(self, state: FileIntegratedState) -> str:
        """路由决策 - 根据当前步骤决定下一个节点"""
        current_step = state.get("current_step", "start")

        if current_step == "start":
            return "process_file"
        elif current_step == "requirement_analysis":
            return "requirement_analysis"
        elif current_step == "test_case_generation":
            return "test_case_generation"
        elif current_step == "completion":
            return "save_results"
        elif current_step == "error":
            return "error_handling"
        else:
            return END

    async def build_workflow(self) -> StateGraph:
        """构建完整的工作流"""
        # 创建状态图
        workflow = StateGraph(FileIntegratedState)

        # 添加节点
        workflow.add_node("process_file", self.process_file_node)
        workflow.add_node("requirement_analysis", self.requirement_analysis_node)
        workflow.add_node("test_case_generation", self.test_case_generation_node)
        workflow.add_node("save_results", self.save_results_node)
        workflow.add_node("error_handling", self.error_handling_node)

        # 添加边
        workflow.add_edge(START, "process_file")

        # 添加条件边
        workflow.add_conditional_edges(
            "process_file",
            self.route_decision,
            {
                "requirement_analysis": "requirement_analysis",
                "error_handling": "error_handling"
            }
        )

        workflow.add_conditional_edges(
            "requirement_analysis",
            self.route_decision,
            {
                "test_case_generation": "test_case_generation",
                "error_handling": "error_handling"
            }
        )

        workflow.add_conditional_edges(
            "test_case_generation",
            self.route_decision,
            {
                "save_results": "save_results",
                "error_handling": "error_handling"
            }
        )

        workflow.add_conditional_edges(
            "save_results",
            self.route_decision,
            {
                END: END
            }
        )

        workflow.add_conditional_edges(
            "error_handling",
            self.route_decision,
            {
                END: END
            }
        )

        # 编译工作流
        return workflow.compile()

    async def process_file_to_test_cases(self, messages: List[Any]) -> Dict[str, Any]:
        """主要接口：处理文件并生成测试用例

        Args:
            messages: 包含文件上传的消息列表

        Returns:
            包含处理结果的字典：
            - success: 是否成功
            - requirement_analysis: 需求分析结果
            - test_cases: 测试用例（JSON字符串）
            - test_cases_json: 测试用例（解析后的JSON数组）
            - file_type: 检测到的文件类型
            - file_content: 解析后的文件内容
            - error_message: 错误信息（如果有）
        """
        try:
            # 确保已初始化
            await self.initialize()

            # 构建工作流
            workflow = await self.build_workflow()

            # 初始状态
            initial_state = {
                "messages": [],
                "original_messages": messages,
                "file_type": "text",
                "file_content": "",
                "requirement_analysis": {},
                "test_cases": "",
                "test_cases_json": [],
                "current_step": "start",
                "error_message": ""
            }

            # 运行工作流
            result = workflow.invoke(initial_state, config={"recursion_limit": 30})

            # 构建返回结果
            return {
                "success": result.get("current_step") == "completed",
                "requirement_analysis": result.get("requirement_analysis", {}),
                "test_cases": result.get("test_cases", ""),
                "test_cases_json": result.get("test_cases_json", []),
                "file_type": result.get("file_type", ""),
                "file_content": result.get("file_content", ""),
                "error_message": result.get("error_message", ""),
                "final_messages": result.get("messages", [])
            }

        except Exception as e:
            logger.error(f"处理文件到测试用例时出错: {e}")
            return {
                "success": False,
                "error_message": f"系统错误: {str(e)}",
                "requirement_analysis": {},
                "test_cases": "",
                "test_cases_json": [],
                "file_type": "",
                "file_content": ""
            }

# 创建全局实例
_file_integrated_agent = None

async def get_file_integrated_agent() -> FileIntegratedTestCaseAgent:
    """获取文件集成测试用例生成智能体实例（单例模式）"""
    global _file_integrated_agent
    if _file_integrated_agent is None:
        _file_integrated_agent = FileIntegratedTestCaseAgent()
        await _file_integrated_agent.initialize()
    return _file_integrated_agent

# 便捷函数
async def generate_test_cases_from_file(messages: List[Any]) -> Dict[str, Any]:
    """便捷函数：从文件生成测试用例

    Args:
        messages: 包含文件上传的消息列表

    Returns:
        处理结果字典
    """
    agent = await get_file_integrated_agent()
    return await agent.process_file_to_test_cases(messages)
