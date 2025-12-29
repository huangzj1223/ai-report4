# 文件到测试用例集成工作流设计

## 1. 架构概述

设计一个保持模块独立性的集成工作流，实现从文件上传到测试用例生成的完整自动化流程。

### 1.1 核心原则
- **模块独立性**：不修改现有的 file_rag 和 testcase_generate 模块
- **数据流清晰**：明确各阶段的数据传递格式
- **错误处理完善**：每个节点都有独立的错误处理机制
- **可扩展性**：便于后续添加新的文件类型或处理节点

### 1.2 工作流阶段
1. **文件上传与类型检测** → FileChatEngine
2. **文件内容解析** → FileChatEngine (PDF/图片/文本处理)
3. **需求分析** → RequirementsAnalyzeAgent
4. **测试用例生成** → TestCaseGenerateAgent
5. **结果保存** → Excel导出工具

## 2. 数据流设计

### 2.1 输入格式
```python
{
    "messages": [
        {
            "type": "human",
            "content": [
                {"type": "text", "text": "请分析这个文件"},
                {"type": "file", "mime_type": "application/pdf", "data": "base64_data"}
            ]
        }
    ]
}
```

### 2.2 中间状态
```python
{
    "file_type": "pdf|image|text",
    "file_content": "解析后的文本内容",
    "requirement_analysis": {
        "summary": "需求摘要",
        "features": [{"name": "功能名", "desc": "功能描述"}],
        "modules": [],
        "scenarios": [],
        "constraints": [],
        "risks": [],
        "questions": []
    },
    "test_cases": "JSON格式的测试用例",
    "test_cases_json": [{"用例ID": "TC001", ...}],
    "current_step": "当前处理阶段",
    "error_message": "错误信息"
}
```

## 3. 节点设计

### 3.1 文件处理节点 (FileProcessingNode)
- 调用 FileChatEngine 检测文件类型
- 解析文件内容为文本
- 处理异常情况（文件损坏、格式不支持等）

### 3.2 需求分析节点 (RequirementAnalysisNode)
- 调用 requirements_analyze_agent.analyze_requirements
- 将文件内容转换为结构化需求信息
- 验证分析结果的完整性

### 3.3 测试用例生成节点 (TestCaseGenerationNode)
- 调用 test_case_generate_agent.generate_test_cases
- 基于需求分析结果生成测试用例
- 包含评审机制确保质量

### 3.4 结果保存节点 (ResultSavingNode)
- 将测试用例保存为Excel文件
- 生成时间戳文件名
- 返回保存结果和下载链接

## 4. 错误处理策略

### 4.1 分层错误处理
- 每个节点独立处理自己的异常
- 错误信息通过状态传递给后续节点
- 支持错误恢复和重试机制

### 4.2 错误类型分类
- **文件处理错误**：格式不支持、文件损坏
- **内容解析错误**：提取失败、内容为空
- **需求分析错误**：AI模型响应异常
- **测试用例生成错误**：生成失败、格式错误
- **保存错误**：文件权限、磁盘空间

## 5. 性能优化

### 5.1 异步处理
- 使用 async/await 提高并发性能
- 大文件处理使用流式读取
- AI模型调用设置超时机制

### 5.2 缓存策略
- 文件处理结果缓存
- AI模型响应缓存
- 避免重复处理相同文件

## 6. 监控与日志

### 6.1 流程监控
- 每个节点的执行时间统计
- 成功率和错误率监控
- 性能瓶颈识别

### 6.2 日志记录
- 结构化日志格式
- 敏感信息脱敏
- 日志级别动态调整

## 7. 使用示例

### 7.1 基本使用方式
```python
from testcase_generate.integrated_workflow import generate_test_cases_from_file_integrated
from langchain_core.messages import HumanMessage
import base64

# 准备文件内容
file_content = "用户登录功能需求：..."
encoded_content = base64.b64encode(file_content.encode()).decode()

# 构建消息
messages = [
    HumanMessage(content=[
        {"type": "text", "text": "请分析这个需求文档"},
        {"type": "file", "mime_type": "text/plain", "data": encoded_content}
    ])
]

# 调用集成工作流
result = await generate_test_cases_from_file_integrated(messages)

if result["success"]:
    print(f"测试用例已生成: {result['output_file']}")
    print(f"生成了 {len(result['test_cases_json'])} 个测试用例")
else:
    print(f"处理失败: {result['error_message']}")
```

### 7.2 REST API使用方式
```bash
# 上传文件
curl -X POST "http://localhost:8000/api/upload-and-generate" \
  -F "file=@requirement.pdf" \
  -F "user_text=请分析这个PDF文档"

# 查询任务状态
curl "http://localhost:8000/api/task-status/task_20241210_143022_abc123"

# 获取处理结果
curl "http://localhost:8000/api/task-result/task_20241210_143022_abc123"

# 下载Excel文件
curl -O "http://localhost:8000/api/download/task_20241210_143022_abc123"
```

## 8. 性能基准

### 8.1 处理时间基准
- **文本文件** (< 1MB): 5-15秒
- **PDF文件** (< 10页): 15-30秒
- **PDF文件** (10-50页): 30-60秒
- **图片文件** (单张): 10-20秒

### 8.2 资源使用
- **内存使用**: 峰值约500MB (大文件处理时)
- **CPU使用**: 中等，主要在AI模型调用时
- **磁盘空间**: 临时文件 + 输出Excel文件

## 9. 错误码说明

| 错误码 | 说明 | 解决方案 |
|--------|------|----------|
| FILE_FORMAT_UNSUPPORTED | 不支持的文件格式 | 转换为PDF、图片或文本格式 |
| FILE_TOO_LARGE | 文件过大 | 分割文件或压缩后上传 |
| CONTENT_EXTRACTION_FAILED | 内容提取失败 | 检查文件是否损坏 |
| AI_MODEL_ERROR | AI模型调用失败 | 检查网络连接和API配置 |
| EXCEL_SAVE_FAILED | Excel保存失败 | 检查磁盘空间和权限 |

## 10. 扩展指南

### 10.1 添加新的文件类型支持
1. 在FileChatEngine中添加新的处理器
2. 更新文件类型检测逻辑
3. 在集成工作流中添加对应的处理分支

### 10.2 添加新的处理节点
1. 在IntegratedWorkflowState中添加新的状态字段
2. 实现新的节点处理函数
3. 更新路由决策逻辑
4. 在工作流图中添加新节点和边

### 10.3 自定义测试用例格式
1. 修改test_case_generate_agent中的生成逻辑
2. 更新Excel导出工具的列定义
3. 调整评审机制的评价标准
