# 部署说明

## 本地运行

```bash
python3 teaching_resource_pipeline.py --limit 1
uvicorn teaching_chain.api:app --host 0.0.0.0 --port 8000
```

## Docker 运行

```bash
docker compose up --build
```

启动后访问 `http://localhost:8000/`，可通过 `/tasks/build` 和 `/tasks/batch` 生成资源包。

## 数据目录

- `samples/output/textbooks_md`: MinerU 转出的教材 Markdown。
- `教育赛题/学情分析`: 学情分析文件。
- `samples/output/teaching_chain`: 默认教学资源包输出目录。

## 可扩展点

- 把 `knowledge.py` 替换为 LLM/RAG 知识抽取。
- 把 `generator.py` 替换为更强的题目生成和 PPT 生成服务。
- 把 `vector_index.py` 替换为 FAISS、Milvus 或 pgvector。
- 把 `tasking.py` 接入 Redis/Celery，实现真正异步任务队列。
