"""
集成工作流API接口

提供REST API接口，支持文件上传和测试用例生成，
可以直接集成到现有的Web应用中。
"""
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse, JSONResponse
from typing import List, Dict, Any, Optional
import os
import tempfile
import base64
import asyncio
import logging
from datetime import datetime

from langchain_core.messages import HumanMessage

from integrated_workflow import generate_test_cases_from_file_integrated

logger = logging.getLogger(__name__)

app = FastAPI(title="文件到测试用例集成API", version="1.0.0")

# 全局变量存储处理结果
processing_results = {}

class FileUploadHandler:
    """文件上传处理器"""
    
    @staticmethod
    async def read_upload_file(file: UploadFile) -> bytes:
        """读取上传的文件内容"""
        try:
            content = await file.read()
            return content
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"读取文件失败: {str(e)}")
    
    @staticmethod
    def get_mime_type(filename: str) -> str:
        """根据文件名获取MIME类型"""
        ext = os.path.splitext(filename)[1].lower()
        mime_types = {
            '.pdf': 'application/pdf',
            '.txt': 'text/plain',
            '.md': 'text/markdown',
            '.jpg': 'image/jpeg',
            '.jpeg': 'image/jpeg',
            '.png': 'image/png',
            '.gif': 'image/gif',
            '.bmp': 'image/bmp'
        }
        return mime_types.get(ext, 'application/octet-stream')
    
    @staticmethod
    def create_message_from_file(file_content: bytes, filename: str, user_text: str = "") -> List[Any]:
        """从文件内容创建消息格式"""
        mime_type = FileUploadHandler.get_mime_type(filename)
        encoded_content = base64.b64encode(file_content).decode()
        
        content_parts = []
        if user_text:
            content_parts.append({"type": "text", "text": user_text})
        
        content_parts.append({
            "type": "file",
            "mime_type": mime_type,
            "data": encoded_content,
            "metadata": {"filename": filename}
        })
        
        return [HumanMessage(content=content_parts)]

@app.post("/api/upload-and-generate")
async def upload_and_generate_test_cases(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user_text: Optional[str] = "请分析这个文件并生成测试用例"
):
    """
    上传文件并生成测试用例
    
    Args:
        file: 上传的文件
        user_text: 用户提供的额外说明文本
        
    Returns:
        处理结果，包含任务ID和状态信息
    """
    try:
        # 读取文件内容
        file_content = await FileUploadHandler.read_upload_file(file)
        
        # 创建消息格式
        messages = FileUploadHandler.create_message_from_file(
            file_content, file.filename, user_text
        )
        
        # 生成任务ID
        task_id = f"task_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{hash(file.filename)}"
        
        # 异步处理任务
        background_tasks.add_task(
            process_file_async, 
            task_id, 
            messages, 
            file.filename
        )
        
        return {
            "success": True,
            "task_id": task_id,
            "message": "文件已上传，正在处理中...",
            "filename": file.filename,
            "file_type": FileUploadHandler.get_mime_type(file.filename)
        }
        
    except Exception as e:
        logger.error(f"文件上传处理失败: {e}")
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")

@app.get("/api/task-status/{task_id}")
async def get_task_status(task_id: str):
    """获取任务处理状态"""
    if task_id not in processing_results:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    result = processing_results[task_id]
    
    return {
        "task_id": task_id,
        "status": "completed" if result.get("processed", False) else "processing",
        "success": result.get("success", False),
        "error_message": result.get("error_message", ""),
        "processing_time": result.get("processing_time", {}),
        "output_file": result.get("output_file", "")
    }

@app.get("/api/task-result/{task_id}")
async def get_task_result(task_id: str):
    """获取完整的任务处理结果"""
    if task_id not in processing_results:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    result = processing_results[task_id]
    
    if not result.get("processed", False):
        raise HTTPException(status_code=400, detail="任务尚未处理完成")
    
    return {
        "task_id": task_id,
        "success": result.get("success", False),
        "file_type": result.get("file_type", ""),
        "requirement_analysis": result.get("requirement_analysis", {}),
        "test_cases": result.get("test_cases", ""),
        "test_cases_json": result.get("test_cases_json", []),
        "output_file": result.get("output_file", ""),
        "processing_time": result.get("processing_time", {}),
        "error_message": result.get("error_message", ""),
        "final_messages": result.get("final_messages", [])
    }

@app.get("/api/download/{task_id}")
async def download_result_file(task_id: str):
    """下载生成的Excel文件"""
    if task_id not in processing_results:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    result = processing_results[task_id]
    output_file = result.get("output_file", "")
    
    if not output_file or not os.path.exists(output_file):
        raise HTTPException(status_code=404, detail="结果文件不存在")
    
    return FileResponse(
        path=output_file,
        filename=os.path.basename(output_file),
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

@app.delete("/api/task/{task_id}")
async def delete_task(task_id: str):
    """删除任务和相关文件"""
    if task_id not in processing_results:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    result = processing_results[task_id]
    output_file = result.get("output_file", "")
    
    # 删除生成的文件
    if output_file and os.path.exists(output_file):
        try:
            os.remove(output_file)
        except Exception as e:
            logger.warning(f"删除文件失败: {e}")
    
    # 删除任务记录
    del processing_results[task_id]
    
    return {"success": True, "message": "任务已删除"}

@app.get("/api/tasks")
async def list_tasks():
    """列出所有任务"""
    tasks = []
    for task_id, result in processing_results.items():
        tasks.append({
            "task_id": task_id,
            "status": "completed" if result.get("processed", False) else "processing",
            "success": result.get("success", False),
            "file_type": result.get("file_type", ""),
            "output_file": result.get("output_file", ""),
            "created_at": result.get("created_at", "")
        })
    
    return {"tasks": tasks}

async def process_file_async(task_id: str, messages: List[Any], filename: str):
    """异步处理文件"""
    try:
        logger.info(f"开始处理任务 {task_id}: {filename}")
        
        # 初始化任务状态
        processing_results[task_id] = {
            "processed": False,
            "success": False,
            "created_at": datetime.now().isoformat(),
            "filename": filename
        }
        
        # 调用集成工作流处理
        result = await generate_test_cases_from_file_integrated(messages)
        
        # 更新任务结果
        result["processed"] = True
        processing_results[task_id] = result
        
        logger.info(f"任务 {task_id} 处理完成，成功: {result.get('success', False)}")
        
    except Exception as e:
        logger.error(f"任务 {task_id} 处理失败: {e}")
        processing_results[task_id] = {
            "processed": True,
            "success": False,
            "error_message": str(e),
            "created_at": datetime.now().isoformat(),
            "filename": filename
        }

@app.get("/")
async def root():
    """API根路径"""
    return {
        "message": "文件到测试用例集成API",
        "version": "1.0.0",
        "endpoints": {
            "upload": "/api/upload-and-generate",
            "status": "/api/task-status/{task_id}",
            "result": "/api/task-result/{task_id}",
            "download": "/api/download/{task_id}",
            "delete": "/api/task/{task_id}",
            "list": "/api/tasks"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
