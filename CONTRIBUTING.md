# 贡献指南

请先阅读[运行配置](docs/configuration.md)和[工作流说明](docs/architecture.md)。默认测试使用本地样本、临时数据库和外部服务替身，无需 GPU 或 API 密钥。

## 本地检查

使用 Python 3.12、uv 和 Node.js 22，在仓库根目录执行以下命令。

```sh
uv sync --frozen --python 3.12
uv run --frozen ruff check app tests evaluations
uv run --frozen python -m pytest -q
uv run --frozen python -m evaluations.benchmark
npm ci --prefix frontend
npm run build --prefix frontend
```

修改检索逻辑时，请同时检查有证据和无证据的查询。[检索评估脚本](evaluations/benchmark.py)对 90 个模板查询计算平均 Recall@5，另统计 10 个域外查询中返回空结果的数量。指标只覆盖内置语料的检索过程。若结果与[基线](evaluations/results.json)不同，请在提交说明中解释变化。

修改工作流时，请覆盖受影响的状态迁移和失败路径。修改前端时，请在浏览器中验证任务创建、进度更新、报告下载和证据不足提示。

## 提交变更

- 报告问题时附上复现步骤、运行模式、预期行为与实际结果。请移除密钥、私人查询和原始业务数据。
- 每个拉取请求聚焦一个问题，说明变更原因、测试命令和结果。涉及用户可见行为时，同步更新文档或截图。
- 请勿提交本地权重、运行目录、环境文件或未脱敏日志。
