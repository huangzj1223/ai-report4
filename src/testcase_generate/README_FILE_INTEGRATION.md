# 文件集成测试用例生成智能体

## 概述

本模块将文件处理引擎与测试用例生成流程完全集成，实现了从上传文件到测试用例的端到端自动化处理。

## 核心特性

### 🔄 完整的文件处理流程
1. **自动文件类型检测** - 支持 PDF、图片（JPEG/PNG）、文本文件
2. **智能内容解析** - 使用 file_rag 引擎提取文件内容
3. **多模态支持** - PDF 中的图片可被多模态 LLM 分析
4. **表格识别** - 自动识别文档中的表格内容

### 🤖 智能测试用例生成
1. **需求分析** - 自动提取模块、功能点、场景、约束等
2. **测试用例生成** - 基于分析结果生成结构化测试用例
3. **质量评审** - 自动评审测试用例的完整性和准确性
4. **Excel 导出** - 自动生成格式化的 Excel 文件

### 🛠️ 集成方式
1. **独立智能体** - `FileIntegratedTestCaseAgent`
2. **Supervisor 集成** - `FileIntegratedSupervisorState`
3. **便捷接口** - 简化的函数调用接口

## 文件结构

```
src/testcase_generate/
├── file_integrated_agent.py          # 核心集成智能体
├── file_integrated_supervisor.py     # Supervisor 集成
├── test_file_integration.py          # 测试脚本
├── README_FILE_INTEGRATION.md       # 本文档
├── test_case_generate_agent.py       # 原有测试用例生成
├── supervisor_workflow.py           # 原有 Supervisor
└── requirements_analyze_agent.py    # 原有需求分析
```

## 使用方法

### 方法一：直接使用集成智能体

```python
from testcase_generate.file_integrated_agent import generate_test_cases_from_file
from langchain_core.messages import HumanMessage

# 构建包含文件的消息
message = HumanMessage(content=[
    {'type': 'text', 'text': '请根据这个文档生成测试用例'},
    {'type': 'file', 'source_type': 'base64', 'mime_type': 'application/pdf',
     'data': 'JVBERi0xLjc...', 'metadata': {'filename': 'requirements.pdf'}}
])

# 处理文件并生成测试用例
result = await generate_test_cases_from_file([message])

if result['success']:
    print(f"文件类型: {result['file_type']}")
    print(f"功能点数量: {len(result['requirement_analysis']['features'])}")
    print(f"测试用例数量: {len(result['test_cases_json'])}")
else:
    print(f"处理失败: {result['error_message']}")
```

### 方法二：使用增强的 Supervisor 工作流

```python
from testcase_generate.file_integrated_supervisor import run_file_integrated_pipeline

# 支持文件上传和纯文本
messages = [
    HumanMessage(content=[
        {'type': 'text', 'text': '分析这个需求文档'},
        {'type': 'file', 'source_type': 'base64', 'mime_type': 'text/plain',
         'data': 'dGVzdCBjb250ZW50...', 'metadata': {'filename': 'requirements.txt'}}
    ])
]

# 运行完整管道
result = await run_file_integrated_pipeline(messages)

print(f"报告预览:\n{result['report_md'][:500]}...")
```

## 支持的文件格式

### PDF 文件 (.pdf)
- ✅ 文本内容提取
- ✅ 图片内容分析（多模态 LLM）
- ✅ 表格结构识别
- ✅ 页面结构保持

### 图片文件 (.jpg, .jpeg, .png, .gif, .bmp)
- ✅ 图片内容描述
- ✅ 文字识别（OCR）
- ✅ 表格和图表分析
- ✅ 需求图理解

### 文本文件 (.txt, .md)
- ✅ 纯文本内容提取
- ✅ Markdown 格式支持
- ✅ 结构化内容解析

## 输出结果

### 需求分析结果
```json
{
    "summary": "需求摘要",
    "modules": ["模块1", "模块2"],
    "features": [
        {"name": "功能A", "desc": "功能描述"},
        {"name": "功能B", "desc": "功能描述"}
    ],
    "scenarios": ["场景1", "场景2"],
    "constraints": ["约束1", "约束2"],
    "risks": ["风险1", "风险2"],
    "questions": ["问题1", "问题2"]
}
```

### 测试用例结果
```json
[
    {
        "用例ID": "TC001",
        "用例标题": "正常登录测试",
        "前置条件": "用户已注册",
        "测试步骤": "1. 打开登录页面\n2. 输入用户名密码\n3. 点击登录",
        "预期结果": "成功登录并跳转到首页",
        "优先级": "高",
        "用例类型": "功能测试"
    }
]
```

### Excel 文件输出
- 📊 专业格式化表格
- 🎨 自动列宽调整
- 📋 表头样式美化
- 🔄 支持追加模式

## 配置要求

### 环境变量
确保以下环境变量已配置（在 `.env` 文件中）：
```env
# LLM 配置
LLM_API_KEY=your_deepseek_api_key
LLM_API_BASE=https://api.deepseek.com/v1
LLM_MODEL=deepseek-chat

# 图片解析配置
IMAGE_PARSER_API_KEY=your_image_parser_api_key
IMAGE_PARSER_API_BASE=https://ark.cn-beijing.volces.com/api/v3
IMAGE_PARSER_MODEL=doubao-seed-1-6-vision-250815

# PDF 多模态处理
ENABLE_PDF_MULTIMODAL=true
PDF_EXTRACT_IMAGES=true
```

### 依赖包
确保安装了以下关键包：
```bash
pip install langchain-pymupdf4llm PyMuPDF openpyxl
pip install langchain-deepseek langchain-openai
pip install python-dotenv pydantic-settings
```

## 错误处理

### 常见错误及解决方案

1. **文件类型不支持**
   - 检查文件的 MIME 类型是否正确
   - 确保文件没有损坏

2. **PDF 解析失败**
   - 检查 PDF 文件是否加密
   - 确认 PyMuPDF 版本兼容性

3. **图片分析失败**
   - 检查图片解析 API 配置
   - 确认网络连接正常

4. **测试用例生成失败**
   - 检查文件内容是否包含有效需求
   - 确认 LLM API 配置正确

## 性能优化

### 缓存机制
- PDF 解析结果自动缓存
- 避免重复处理相同文件
- 支持缓存统计和清理

### 异步处理
- 全异步架构设计
- 支持并发文件处理
- 优化大文件处理性能

## 扩展性

### 添加新的文件类型支持
1. 在 `detect_file_type()` 中添加检测逻辑
2. 在 `extract_file_content()` 中添加处理逻辑
3. 更新文档说明

### 自定义测试用例模板
1. 修改 `test_case_generate_agent.py` 中的提示词
2. 调整 JSON 输出格式
3. 更新 Excel 导出逻辑

## 测试

运行测试脚本验证功能：
```bash
cd src/testcase_generate
python test_file_integration.py
```

## 注意事项

1. **不修改 file_rag 目录** - 严格遵守约束，所有集成代码都在 testcase_generate 目录中
2. **向后兼容** - 保持与现有代码的完全兼容性
3. **错误隔离** - 文件处理错误不影响其他功能
4. **资源管理** - 自动清理临时文件和缓存

## 更新日志

### v1.0.0 (2025-12-07)
- ✅ 完成文件处理与测试用例生成的完整集成
- ✅ 支持 PDF、图片、文本文件处理
- ✅ 实现 Supervisor 工作流集成
- ✅ 添加完整的错误处理和测试用例
