# 教材到课堂全链路实现（分层版）

## 新结构
- `core/`: 领域模型与教学逻辑（解析、知识、规划、生成、校验）
- `services/`: 编排服务（PDF->MinerU 输入、流水线、异步任务）
- `infra/`: 基础设施（导出器、任务状态、SQLite 持久化）
- `interfaces/`: 预留给 Web/CLI/消息队列接口扩展

## 主要补齐项
- PDF 直接输入，自动调用 MinerU 转 Markdown
- API 异步任务队列（线程池）
- 任务持久化（SQLite）
- API Key 鉴权（`TEACHING_CHAIN_API_KEY`）
- 质量校验增强（事实一致性、来源绑定、公式类代理校验）

## 运行
`python3 -m teaching_chain.cli --input samples/output/textbooks_md/教材-北京出版社-数学-六年级上册.md --no-students`

`TEACHING_CHAIN_API_KEY=dev-key uvicorn teaching_chain.api:app --host 0.0.0.0 --port 8000`
