"""
文件到测试用例集成工作流

该模块实现从文件上传到测试用例生成的完整自动化流程，
保持原有模块的独立性，通过工作流协调各组件的协作。

特点：
- 模块化设计，不修改现有代码
- 完善的错误处理和状态管理
- 支持多种文件类型（PDF、图片、文本）
- 自动生成Excel格式的测试用例
"""
from __future__ import annotations
import asyncio
import logging
from typing import Dict, Any, List, Optional, Literal
from datetime import datetime

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import MessagesState

# 导入现有模块
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from src.file_rag.engines.file_chat_engine import FileChatEngineFactory
from src.testcase_generate.supervisor_workflow import run_supervisor_pipeline
from src.file_rag.tools.tools import save_test_cases_to_excel

logger = logging.getLogger(__name__)

class IntegratedWorkflowState(MessagesState):
    """集成工作流状态类"""
    # 文件处理相关
    file_type: str = "text"
    file_content: str = ""
    original_messages: List[Any] = []
    
    # 需求分析相关
    requirement_analysis: Dict[str, Any] = {}
    
    # 测试用例生成相关
    test_cases: str = ""
    test_cases_json: List[Dict[str, Any]] = []
    
    # 流程控制
    current_step: str = "start"
    error_message: str = ""
    processing_time: Dict[str, float] = {}
    
    # 结果相关
    output_file: str = ""
    success: bool = False

class IntegratedWorkflowAgent:
    """集成工作流智能体"""
    
    def __init__(self):
        self.file_chat_engine = None
        self._initialized = False
        self.start_time = None
    
    async def initialize(self):
        """异步初始化组件"""
        if self._initialized:
            return
        
        try:
            # 初始化文件聊天引擎
            self.file_chat_engine = await FileChatEngineFactory.create_engine()
            self._initialized = True
            logger.info("Integrated workflow agent initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize integrated workflow agent: {e}")
            raise
    
    async def file_processing_node(self, state: IntegratedWorkflowState) -> IntegratedWorkflowState:
        """文件处理节点"""
        step_start = datetime.now()
        try:
            messages = state.get("original_messages", [])
            
            # 调用文件聊天引擎处理
            result = self.file_chat_engine.graph.invoke({
                "messages": messages,
                "file_type": "auto"  # 让引擎自动检测
            })
            
            # 提取处理结果
            response_messages = result.get("messages", [])
            file_content = ""
            
            if response_messages:
                # 获取最后一条AI消息的内容
                last_message = response_messages[-1]
                if hasattr(last_message, 'content'):
                    file_content = last_message.content
            
            # 检测文件类型
            file_type = self._detect_file_type_from_messages(messages)
            
            processing_time = (datetime.now() - step_start).total_seconds()
            
            return {
                "file_type": file_type,
                "file_content": file_content,
                "current_step": "supervisor_processing",
                "processing_time": {**state.get("processing_time", {}), "file_processing": processing_time}
            }
            
        except Exception as e:
            processing_time = (datetime.now() - step_start).total_seconds()
            logger.error(f"文件处理节点错误: {e}")
            return {
                "error_message": f"文件处理失败: {str(e)}",
                "current_step": "error",
                "processing_time": {**state.get("processing_time", {}), "file_processing": processing_time}
            }
    
    async def supervisor_processing_node(self, state: IntegratedWorkflowState) -> IntegratedWorkflowState:
        """Supervisor处理节点：调用supervisor_workflow完成完整的多步骤处理"""
        step_start = datetime.now()
        try:
            file_content = state.get("file_content", "")
            if not file_content:
                return {
                    "error_message": "文件内容为空，无法进行处理",
                    "current_step": "error"
                }

            logger.info("开始调用supervisor_workflow进行多步骤处理...")

            # 调用supervisor_workflow进行完整的多步骤处理
            supervisor_result = run_supervisor_pipeline(
                requirement_text=file_content,
                data_query_prompt=None  # 可根据需要添加数据查询提示
            )

            logger.info(f"supervisor_workflow处理完成，消息数: {supervisor_result.get('messages_count', 0)}")

            # 从supervisor结果中提取信息
            analysis = supervisor_result.get("analysis", {})
            test_cases = supervisor_result.get("test_cases", "")

            # 尝试解析测试用例JSON
            test_cases_json = []
            if test_cases and test_cases != "[]":
                try:
                    import json
                    import re
                    # 提取JSON数组
                    json_match = re.search(r'\[[\s\S]*\]', test_cases)
                    if json_match:
                        json_str = json_match.group(0)
                        test_cases_json = json.loads(json_str)
                        logger.info(f"成功解析测试用例JSON，数量: {len(test_cases_json)}")
                    else:
                        logger.warning("未找到有效的JSON格式的测试用例")
                except Exception as e:
                    logger.warning(f"解析测试用例JSON失败: {e}")

            processing_time = (datetime.now() - step_start).total_seconds()

            return {
                "requirement_analysis": analysis,
                "test_cases": test_cases,
                "test_cases_json": test_cases_json,
                "current_step": "result_saving",
                "processing_time": {**state.get("processing_time", {}), "supervisor_processing": processing_time},
                "messages": state.get("messages", []) + [
                    AIMessage(content=f"✅ Supervisor多步骤处理完成！\n\n📋 需求分析功能点: {len(analysis.get('features', []))}\n🧪 测试用例数量: {len(test_cases_json)}")
                ]
            }

        except Exception as e:
            processing_time = (datetime.now() - step_start).total_seconds()
            logger.error(f"supervisor处理节点错误: {e}")
            return {
                "error_message": f"supervisor处理失败: {str(e)}",
                "current_step": "error",
                "processing_time": {**state.get("processing_time", {}), "supervisor_processing": processing_time}
            }
    

    
    async def result_saving_node(self, state: IntegratedWorkflowState) -> IntegratedWorkflowState:
        """结果保存节点"""
        step_start = datetime.now()
        try:
            test_cases_json = state.get("test_cases_json", [])
            if not test_cases_json:
                return {
                    "error_message": "没有有效的测试用例数据可以保存",
                    "current_step": "error"
                }
            
            # 生成文件名（包含时间戳）
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"test_cases_integrated_{timestamp}.xlsx"
            
            # 保存到Excel文件
            save_result = save_test_cases_to_excel(test_cases_json, output_file)
            logger.info(f"测试用例已保存: {save_result}")
            
            processing_time = (datetime.now() - step_start).total_seconds()
            total_time = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
            
            return {
                "output_file": output_file,
                "success": True,
                "current_step": "completed",
                "processing_time": {**state.get("processing_time", {}), "result_saving": processing_time, "total": total_time},
                "messages": state.get("messages", []) + [
                    AIMessage(content=f"✅ 集成工作流执行完成！\n\n📁 测试用例已保存到: {output_file}\n\n{save_result}")
                ]
            }
            
        except Exception as e:
            processing_time = (datetime.now() - step_start).total_seconds()
            logger.error(f"结果保存节点错误: {e}")
            return {
                "error_message": f"保存结果失败: {str(e)}",
                "current_step": "error",
                "processing_time": {**state.get("processing_time", {}), "result_saving": processing_time}
            }
    
    def error_handling_node(self, state: IntegratedWorkflowState) -> IntegratedWorkflowState:
        """错误处理节点"""
        error_message = state.get("error_message", "未知错误")
        logger.error(f"流程出错: {error_message}")
        
        total_time = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
        
        return {
            "messages": state.get("messages", []) + [
                AIMessage(content=f"❌ 集成工作流执行失败\n\n错误信息: {error_message}")
            ],
            "current_step": "completed",
            "success": False,
            "processing_time": {**state.get("processing_time", {}), "total": total_time}
        }
    
    def route_decision(self, state: IntegratedWorkflowState) -> str:
        """路由决策函数"""
        current_step = state.get("current_step", "start")

        if current_step == "start":
            return "file_processing"
        elif current_step == "supervisor_processing":
            return "supervisor_processing"
        elif current_step == "result_saving":
            return "result_saving"
        elif current_step == "error":
            return "error_handling"
        else:
            return END
    
    def _detect_file_type_from_messages(self, messages: List[Any]) -> str:
        """从消息中检测文件类型"""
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
    
    async def build_workflow(self) -> StateGraph:
        """构建完整的工作流"""
        workflow = StateGraph(IntegratedWorkflowState)

        # 添加节点
        workflow.add_node("file_processing", self.file_processing_node)
        workflow.add_node("supervisor_processing", self.supervisor_processing_node)
        workflow.add_node("result_saving", self.result_saving_node)
        workflow.add_node("error_handling", self.error_handling_node)

        # 添加边
        workflow.add_edge(START, "file_processing")

        # 添加条件边
        workflow.add_conditional_edges(
            "file_processing",
            self.route_decision,
            {
                "supervisor_processing": "supervisor_processing",
                "error_handling": "error_handling"
            }
        )

        workflow.add_conditional_edges(
            "supervisor_processing",
            self.route_decision,
            {
                "result_saving": "result_saving",
                "error_handling": "error_handling"
            }
        )

        workflow.add_conditional_edges(
            "result_saving",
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

        return workflow.compile()
    
    async def process_file_to_test_cases(self, messages: List[Any]) -> Dict[str, Any]:
        """主要接口：处理文件并生成测试用例"""
        self.start_time = datetime.now()
        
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
                "error_message": "",
                "processing_time": {},
                "output_file": "",
                "success": False
            }
            
            # 运行工作流
            result = workflow.invoke(initial_state, config={"recursion_limit": 30})
            
            # 构建返回结果
            return {
                "success": result.get("success", False),
                "requirement_analysis": result.get("requirement_analysis", {}),
                "test_cases": result.get("test_cases", ""),
                "test_cases_json": result.get("test_cases_json", []),
                "file_type": result.get("file_type", ""),
                "file_content": result.get("file_content", ""),
                "output_file": result.get("output_file", ""),
                "error_message": result.get("error_message", ""),
                "processing_time": result.get("processing_time", {}),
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
                "file_content": "",
                "output_file": "",
                "processing_time": {}
            }

# 创建全局实例
_integrated_agent = None

async def get_integrated_agent() -> IntegratedWorkflowAgent:
    """获取集成工作流智能体实例（单例模式）"""
    global _integrated_agent
    if _integrated_agent is None:
        _integrated_agent = IntegratedWorkflowAgent()
        await _integrated_agent.initialize()
    return _integrated_agent

# 便捷函数
async def generate_test_cases_from_file_integrated(messages: List[Any]) -> Dict[str, Any]:
    """便捷函数：从文件生成测试用例（集成工作流版本）
    
    Args:
        messages: 包含文件上传的消息列表
        
    Returns:
        处理结果字典，包含完整的执行信息
    """
    agent = await get_integrated_agent()
    return await agent.process_file_to_test_cases(messages)
