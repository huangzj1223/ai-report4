# Supervisor 模式项目说明

本项目基于 LangGraph + LangChain 实现了一个“Supervisor（主管）”多智能体编排流程：
- 支持前端上传需求文档（doc/docx/pdf）
- 将文档解析为纯文本
- 由 Supervisor 调度“需求分析专家”和“测试用例专家”等智能体协作完成分析与测试用例生成
- 返回结构化 JSON 与 Markdown 报告，便于前端渲染

## 目录结构

- api_server.py               # FastAPI 服务：上传接口 + 调用 Supervisor 流程
- file_parsers.py             # 文档解析（docx/pdf，doc 走 Windows Word 转 docx）
- requirements_analyze_agent.py # 需求分析专家（requirements_analyze_agent.py）
- supervisor_workflow.py      # Supervisor 编排与报告拼装
- test_case_generate_agent.py # 测试用例生成工作流（已支持外部 requirement）
- supervisor_mode_详解.py      # Supervisor 模式详解（教学示例）
- multi_agent_example.py      # 多智能体组合示例（演示用）
- requirements.txt            # 依赖清单

## 依赖安装

```bash
pip install -r requirements.txt
```

额外说明：
- 需要设置 LLM 的密钥（示例使用 DeepSeek）。在项目根目录创建 .env：
  ```env
  DEEPSEEK_API_KEY=你的密钥
  ```
- 解析 .doc 依赖 Windows + 已安装 Microsoft Word（通过 COM 转 docx）。若无 Word，建议前端将 .doc 转为 .docx 再上传。

## 运行服务

```bash
uvicorn api_server:app --host 0.0.0.0 --port 8088 --reload
```

打开文档页测试上传接口：http://localhost:8088/docs

## 接口说明

### POST /api/upload_requirement
- 功能：接收前端上传的需求文档，触发 Supervisor 流程
- Content-Type：multipart/form-data
- 字段：file（必填）
- 支持格式：.doc, .docx, .pdf

请求示例（cURL）：
```bash
curl -X POST http://localhost:8088/api/upload_requirement \
  -F "file=@./需求文档.pdf"
```

成功响应示例（200）：
```json
{
  "status": "success",
  "filename": "需求文档.pdf",
  "format": "pdf",
  "analysis": {
    "summary": "...",
    "modules": ["用户管理", "登录"],
    "features": [{"name": "登录", "desc": "用户名/密码登录..."}],
    "scenarios": ["正常登录", "密码错误"],
    "constraints": ["密码最短 8 位"],
    "risks": ["弱口令"],
    "questions": ["是否需多因素认证？"]
  },
  "test_cases": "[ { \"用例ID\": \"TC001\", ... } ]",
  "report_md": "# 需求到测试用例报告\n...（Markdown 文本）"
}
```

错误响应：
- 400：格式不支持 / 解析失败 / 未选择文件
- 500：服务内部错误

### GET /ok
- 健康检查

### GET /api/report_example
- 返回示例 Markdown 文本，便于前端联调渲染

## Supervisor 编排逻辑

模块：supervisor_workflow.py

- 状态（SupervisorState）：
  - messages：对话历史
  - next_agent：路由决策
  - requirement_text：解析后的需求原文
  - analysis：需求分析结果（dict）
  - test_cases：测试用例 JSON 字符串
  - report_md：最终 Markdown 报告

- 流程：
  1) START → Supervisor（supervisor_node）
  2) 如果没有 analysis → 需求分析专家（requirement_expert_node）
  3) 如果已有 analysis 但没有 test_cases → 测试用例专家（test_case_expert_node）
  4) 两者齐全时，询问是否需要数据专家，否则 FINISH → END
  5) 专家执行结束后返回 Supervisor，形成循环直到结束

- 报告生成：build_report_md 汇总 analysis 与 test_cases 输出 Markdown 供前端渲染

## 需求分析专家（requirements_analyze_agent.py）
- 输入：需求纯文本
- 输出：结构化 JSON，字段包含：summary/modules/features/scenarios/constraints/risks/questions
- 内置稳健的 JSON 解析与兜底逻辑，确保即使 LLM 输出不完全规范也能返回可用结构

## 测试用例生成（test_case_generate_agent.py）
- 已支持外部传入 requirement 字段
- 提供 generate_test_cases(requirement: str) 便捷接口
- 内部仍使用 LangGraph 工作流：
  - 节点1：生成测试用例
  - 节点2：评审与反馈
  - 条件边：通过则保存/结束；否则回到生成节点继续（至多 3 次）

## 前端对接建议

- 使用 multipart/form-data 上传，字段名 file
- 收到返回后：
  - analysis：做需求概览展示（模块、功能、场景、风险等）
  - test_cases：作为 JSON 展示或导出 Excel（前端自行处理或调用已有工具）
  - report_md：渲染为 Markdown 预览与下载

## 扩展点

- 数据查询专家：可接入 sql_agent.py，完成需求-数据-测试联动
- 测试用例落库：将 JSON 存入项目管理/测试平台（如禅道/禅测/自研系统）
- 报告导出：后端生成 PDF/HTML 报告供下载
- 权限与审计：接入登录态、操作审计、限流等

## 常见问题

1. .doc 解析失败？
   - 需要 Windows + 安装 Microsoft Word，并安装 pywin32
   - 或者先将 .doc 转为 .docx 再上传

2. LLM 无法返回严格 JSON？
   - 已做容错，会尝试提取 JSON 片段；仍失败则兜底返回结构框架

3. DeepSeek API 未配置？
   - 在 .env 配置 DEEPSEEK_API_KEY，并确保网络可访问

---

如需进一步定制 Supervisor 策略与专家数量，请告知你的规则与角色职责，我们可继续扩展节点与路由逻辑。

