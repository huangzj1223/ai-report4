"""
FastAPI 服务 - 接收需求文档上传 + Supervisor 工作流编排

功能：
- POST /api/upload_requirement  接收前端上传的需求文档（doc/docx/pdf）
- 解析文档为纯文本
- 调用 Supervisor 工作流（supervisor_workflow.run_supervisor_pipeline）
- 返回结构化 JSON 结果（需求分析、测试用例、Markdown 报告）

运行：
- pip install -r requirements.txt
- uvicorn api_server:app --host 0.0.0.0 --port 8088 --reload

前端联调：
- 使用 multipart/form-data 上传文件，字段名为 file
- 可直接在浏览器打开 http://localhost:8088/docs 使用 Swagger 测试
"""
from __future__ import annotations

import os
import sys
import tempfile
from typing import Any, Dict

# 添加 src 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from fastapi import FastAPI, File, UploadFile, HTTPException, Form, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, FileResponse
from starlette.background import BackgroundTask
from file_rag.tools.tools import save_test_cases_to_excel


from file_parsers import read_requirement_file
from testcase_generate.supervisor_workflow import run_supervisor_pipeline

app = FastAPI(title="Supervisor Pipeline API", version="1.0.0")

# 允许跨域（按需收紧配置）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/ok", summary="健康检查")
def ok():
    return {"status": "ok"}


@app.post("/api/upload_requirement", summary="上传需求文件并运行Supervisor流程")
async def upload_requirement(
    file: UploadFile = File(...),
    data_query_prompt: str | None = Form(None),
):
    """
    接收前端上传的需求文件（doc/docx/pdf），解析后送入 Supervisor 工作流。

    Request:
        multipart/form-data: { file: <UploadFile>, data_query_prompt?: <str> }
        - data_query_prompt（可选）：显式触发数据查询专家的查询意图/问题

    Response (200):
        {
          "status": "success",
          "filename": "原始文件名",
          "format": "docx/pdf/doc->docx",
          "analysis": { ... 需求分析结构化结果 ... },
          "test_cases": "[ ... JSON数组字符串 ... ]",
          "data_query_result": "... 数据查询结论（可选） ...",
          "report_md": "... Markdown 报告 ..."
        }
    """
    # 1) 保存临时文件
    if not file.filename:
        raise HTTPException(status_code=400, detail="未选择文件")

    suffix = os.path.splitext(file.filename)[1].lower()
    if suffix not in {".doc", ".docx", ".pdf"}:
        raise HTTPException(status_code=400, detail="仅支持 doc, docx, pdf 格式")

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            temp_path = tmp.name
            # 保存上传内容到临时文件
            content = await file.read()
            tmp.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"保存临时文件失败: {e}")

    # 2) 解析文本
    try:
        text, fmt = read_requirement_file(temp_path)
    except Exception as e:
        # 清理临时文件
        try:
            os.remove(temp_path)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=f"文件解析失败: {e}")
    finally:
        # 无论是否成功，确保删除临时文件（由解析器可能再生成临时转换文件）
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception:
            pass

    # 3) 运行 Supervisor 工作流
    try:
        result = run_supervisor_pipeline(text, data_query_prompt=data_query_prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Supervisor 流程执行失败: {e}")

    # 4) 返回结果
    return JSONResponse({
        "status": "success",
        "filename": file.filename,
        "format": fmt,
        "analysis": result.get("analysis"),
        "test_cases": result.get("test_cases"),
        "report_md": result.get("report_md"),
    })


@app.get("/api/report_example", response_class=PlainTextResponse, summary="示例：返回Markdown报告格式")
def report_example():
    """用于前端预览 Markdown 渲染的示例接口"""
    example_md = (
        "# 示例报告\n\n"
        "这是一个示例 Markdown。前端可将 /api/upload_requirement 返回的 report_md 直接渲染。\n"
    )
    return example_md


@app.post("/api/export_test_cases", summary="根据测试用例JSON导出Excel并返回文件")
async def export_test_cases(
    payload: Dict[str, Any] = Body(
        ..., example={
            "test_cases": [
                {
                    "用例ID": "TC001",
                    "用例标题": "正常登录测试",
                    "前置条件": "用户已注册",
                    "测试步骤": "1. 打开登录页面\n2. 输入正确用户名和密码\n3. 点击登录",
                    "预期结果": "成功登录并跳转到首页",
                    "优先级": "高",
                    "用例类型": "功能测试"
                }
            ],
            "file_name": "我的测试.xlsx",
            "sheet_name": "测试用例",
            "append": False,
            "columns": None
        }
    )
):
    """
    接收前端传入的测试用例 JSON 数组，生成 Excel 并作为下载返回。

    Request(JSON):
      - test_cases: List[Dict] 测试用例数组（必填）
      - file_name: str 期望下载的文件名（可选，默认 test_cases.xlsx）
      - sheet_name: str 工作表名（可选，默认“测试用例”）
      - append: bool 是否追加（通常为False；使用临时文件时无意义，仅为兼容工具函数）
      - columns: List[str] 指定列顺序（可选）
    """
    from fastapi import HTTPException

    test_cases = payload.get("test_cases")
    file_name: str = payload.get("file_name") or "test_cases.xlsx"
    sheet_name: str = payload.get("sheet_name") or "测试用例"
    append: bool = bool(payload.get("append", False))
    columns = payload.get("columns")

    # 校验输入
    if not isinstance(test_cases, list):
        raise HTTPException(status_code=400, detail="参数 test_cases 必须是列表(JSON数组)。")

    # 生成临时文件
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            temp_path = tmp.name
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建临时文件失败: {e}")

    # 写入Excel
    msg = save_test_cases_to_excel(
        test_cases=test_cases,
        output_file=temp_path,
        sheet_name=sheet_name,
        append=append,
        columns=columns
    )

    # 如果返回消息包含“错误”，认为失败
    if "错误" in msg or "未预期的错误" in msg:
        try:
            os.remove(temp_path)
        except Exception:
            pass
        raise HTTPException(status_code=400, detail=msg)

    # 以下载形式返回，并在发送后删除临时文件
    download_name = file_name if file_name.lower().endswith(".xlsx") else (file_name + ".xlsx")
    return FileResponse(
        path=temp_path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=download_name,
        background=BackgroundTask(os.remove, temp_path)
    )

