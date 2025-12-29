"""
文件解析工具

支持从以下格式提取纯文本：
- .docx（Office Open XML）
- .pdf（只读取文本，不含图片OCR）
- .doc（老版Word，Windows下通过COM自动转换为docx）

注意：
- .doc 解析依赖本机安装 Microsoft Word（Windows 平台）
- 如果无法解析 .doc，将提示用户手动转为 .docx 再上传
"""
from __future__ import annotations

import os
import tempfile
from typing import Tuple

from PyPDF2 import PdfReader
from docx import Document

try:
    import win32com.client  # type: ignore
    HAS_WIN32 = True
except Exception:
    HAS_WIN32 = False


def _read_docx_text(path: str) -> str:
    """读取 docx 文本内容（保持段落换行）"""
    doc = Document(path)
    paragraphs = []
    for p in doc.paragraphs:
        text = (p.text or "").strip()
        paragraphs.append(text)
    return "\n".join(paragraphs).strip()


def _read_pdf_text(path: str) -> str:
    """读取 pdf 文本内容（简单文本提取，忽略图片中的文字）"""
    reader = PdfReader(path)
    texts = []
    for page in reader.pages:
        texts.append((page.extract_text() or "").strip())
    return "\n".join(texts).strip()


def _convert_doc_to_docx_windows(doc_path: str) -> str:
    """
    使用 Windows COM 将 .doc 转换为 .docx，并返回新文件路径。
    需要本机安装 Microsoft Word。
    """
    if not HAS_WIN32:
        raise RuntimeError("未安装 pywin32，无法转换 .doc 到 .docx")

    word = win32com.client.Dispatch("Word.Application")
    word.Visible = False
    try:
        doc = word.Documents.Open(doc_path)
        temp_dir = tempfile.mkdtemp(prefix="doc2docx_")
        out_path = os.path.join(temp_dir, os.path.basename(doc_path) + ".docx")
        # FileFormat = 16 -> wdFormatDocumentDefault (.docx)
        doc.SaveAs(out_path, FileFormat=16)
        doc.Close()
        return out_path
    finally:
        word.Quit()


def read_requirement_file(file_path: str) -> Tuple[str, str]:
    """
    读取需求文档为纯文本。

    Args:
        file_path: 上传文件的本地路径

    Returns:
        (content_text, format_used)
        - content_text: 提取到的纯文本
        - format_used: 实际解析的格式：docx/pdf/doc->docx

    Raises:
        ValueError: 不支持的文件格式
        RuntimeError: 解析失败
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".docx":
        try:
            return _read_docx_text(file_path), "docx"
        except Exception as e:
            raise RuntimeError(f"解析 docx 失败: {e}")
    elif ext == ".pdf":
        try:
            return _read_pdf_text(file_path), "pdf"
        except Exception as e:
            raise RuntimeError(f"解析 pdf 失败: {e}")
    elif ext == ".doc":
        try:
            new_path = _convert_doc_to_docx_windows(file_path)
            return _read_docx_text(new_path), "doc->docx"
        except Exception as e:
            raise RuntimeError(
                "解析 .doc 失败。请安装 Microsoft Word 或将 .doc 转换为 .docx 后再试。详情: " + str(e)
            )
    else:
        raise ValueError("仅支持 doc, docx, pdf 格式")

