# 文件到测试用例集成工作流

## 🎯 项目概述

本项目实现了一个完整的文件到测试用例自动生成集成工作流，支持多种文件格式的上传、解析、需求分析和测试用例生成，最终输出结构化的Excel测试用例文件。

## ✨ 核心特性

- 🔗 **模块化集成**: 保持原有file_rag和testcase_generate模块的独立性
- 📁 **多格式支持**: 支持PDF、图片、文本等多种文件格式
- 🤖 **智能分析**: 自动进行需求分析和测试用例生成
- 🔄 **质量保证**: 内置测试用例评审机制，确保输出质量
- 📊 **性能监控**: 完整的处理时间统计和错误追踪
- 🌐 **REST API**: 提供完整的Web API接口
- ⚡ **异步处理**: 支持大文件和批量处理

## 🏗️ 架构设计

```
前端层 → 集成工作流层 → 现有模块层 → 输出层
```

### 核心组件

1. **IntegratedWorkflowAgent**: 主要的集成工作流协调器
2. **文件处理节点**: 调用FileChatEngine处理各种文件格式
3. **Supervisor处理节点**: 调用supervisor_workflow进行完整的多步骤处理，包括：
   - 需求分析专家（RequirementsAnalyzeAgent）
   - 测试用例专家（TestCaseGenerateAgent）
   - 数据查询专家（可选）
4. **结果保存节点**: 调用Excel导出工具保存结果

## 🔄 工作流程

```
文件上传 → 文件类型检测 → 内容解析 → Supervisor多步骤处理 → Excel导出
                                        ↓
                              需求分析 → 测试用例生成 → 评审机制 → (可选)数据查询
```

**关键改进**: 现在使用supervisor_workflow.py进行完整的多步骤处理，确保每个环节都按正确顺序执行，而不是直接跳转到测试用例生成。

## 📁 文件结构

```
src/testcase_generate/
├── integrated_workflow.py      # 核心集成工作流实现
├── integrated_api.py          # REST API接口
├── quick_start.py             # 命令行快速启动工具
├── test_integrated_workflow.py # 完整测试套件
├── README_INTEGRATION.md      # 本文档
├── INTEGRATED_WORKFLOW_DESIGN.md # 详细设计文档
└── [现有文件...]              # 原有的测试用例生成模块
```

## 🚀 快速开始

### 1. 命令行使用

```bash
# 处理单个文件
python quick_start.py requirement.pdf

# 处理单个文件并添加说明
python quick_start.py requirement.pdf -t "请重点关注登录功能"

# 处理整个目录
python quick_start.py ./documents -d
```

### 2. Python代码使用

```python
from testcase_generate.integrated_workflow import generate_test_cases_from_file_integrated
from langchain_core.messages import HumanMessage
import base64

# 准备文件
with open("requirement.pdf", "rb") as f:
    file_data = f.read()

# 构建消息
messages = [
    HumanMessage(content=[
        {"type": "text", "text": "请分析这个需求文档"},
        {"type": "file", "mime_type": "application/pdf", 
         "data": base64.b64encode(file_data).decode()}
    ])
]

# 处理文件
result = await generate_test_cases_from_file_integrated(messages)

if result["success"]:
    print(f"测试用例已保存到: {result['output_file']}")
else:
    print(f"处理失败: {result['error_message']}")
```

### 3. REST API使用

```bash
# 启动API服务
python integrated_api.py

# 上传文件
curl -X POST "http://localhost:8000/api/upload-and-generate" \
  -F "file=@requirement.pdf" \
  -F "user_text=请重点关注安全性测试"

# 查询处理状态
curl "http://localhost:8000/api/task-status/task_20241210_143022_abc123"

# 下载结果文件
curl -O "http://localhost:8000/api/download/task_20241210_143022_abc123"
```

## 🧪 运行测试

```bash
# 运行完整测试套件
python test_integrated_workflow.py

# 或使用异步方式
import asyncio
from test_integrated_workflow import IntegratedWorkflowTester

async def run_tests():
    tester = IntegratedWorkflowTester()
    await tester.run_all_tests()

asyncio.run(run_tests())
```

## 📊 性能指标

| 文件类型 | 文件大小 | 处理时间 | 内存使用 |
|----------|----------|----------|----------|
| 文本文件 | < 1MB | 5-15秒 | ~200MB |
| PDF文件 | < 10页 | 15-30秒 | ~300MB |
| PDF文件 | 10-50页 | 30-60秒 | ~500MB |
| 图片文件 | 单张 | 10-20秒 | ~250MB |

## 🔧 配置要求

### 系统要求
- Python 3.8+
- 8GB+ RAM (推荐16GB)
- 2GB+ 磁盘空间

### 依赖包
```bash
pip install fastapi uvicorn
pip install langchain langgraph
pip install openpyxl
pip install python-multipart  # 文件上传支持
```

### 环境变量
```bash
# AI模型配置
export DEEPSEEK_API_KEY="your_api_key"

# 可选配置
export LOG_LEVEL="INFO"
export MAX_FILE_SIZE="50MB"
```

## 🐛 故障排除

### 常见问题

1. **文件处理失败**
   - 检查文件格式是否支持
   - 确认文件没有损坏
   - 验证文件大小在限制范围内

2. **AI模型调用失败**
   - 检查API密钥配置
   - 确认网络连接正常
   - 验证API配额充足

3. **Excel保存失败**
   - 检查磁盘空间
   - 确认文件写入权限
   - 验证文件名合法性

### 日志查看

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🤝 贡献指南

1. Fork项目
2. 创建功能分支
3. 提交更改
4. 推送到分支
5. 创建Pull Request

## 📄 许可证

本项目采用MIT许可证 - 详见LICENSE文件

## 📞 支持

如有问题或建议，请：
1. 查看设计文档: `INTEGRATED_WORKFLOW_DESIGN.md`
2. 运行测试套件: `test_integrated_workflow.py`
3. 查看API文档: 启动服务后访问 `http://localhost:8000/docs`

---

**注意**: 本集成方案保持与原有模块的完全兼容性，不会影响现有功能的使用。
