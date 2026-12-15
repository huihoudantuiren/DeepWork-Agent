# DeepWork Agent

[![CI](https://github.com/huihoudantuiren/DeepWork-Agent/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/huihoudantuiren/DeepWork-Agent/actions/workflows/check.yml)
[![License](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

DeepWork Agent 是一个可在本机运行的研究工作台。输入公司、行业和年份，即可比较指标、核对引文，并导出 PDF 报告和 Excel 工作簿。任务进度实时更新，服务重启后可以从上一个已保存的步骤继续。

[运行配置](docs/configuration.md) · [API](docs/api.md) · [架构](docs/architecture.md) · [贡献指南](CONTRIBUTING.md)

![本地 Qwen3 任务结果，包含三家公司销量、同比变化、原文引用和执行记录](docs/workspace.png)

[查看示例报告](docs/sample.pdf) · [下载示例工作簿](docs/sample.xlsx)

## 快速开始

默认配置无需 GPU、模型权重或 API 密钥。安装 Docker Compose 后执行以下命令。

```sh
git clone https://github.com/huihoudantuiren/DeepWork-Agent.git
cd DeepWork-Agent
docker compose up --build
```

也可以在仓库根目录使用 Python 3.12、uv 和 Node.js 22 启动。

```sh
uv sync --frozen --python 3.12
npm ci --prefix frontend
npm run build --prefix frontend
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 [工作台](http://127.0.0.1:8000)，输入「对比 2025 年比亚迪、蔚来和小鹏的销量与同比增速」。点击「开始研究」，完成后可在工作簿的「模拟数据」表中核对上期、本期和同比。

**内置数据均为模拟数据。** 样本覆盖新能源汽车、云计算和咖啡三个行业，年份为 2024 和 2025，默认选择 2025 年。查询依赖关键词匹配，对否定条件和复杂范围的识别有限。样本结果不代表真实经营情况。

## 运行模式

| 模式 | 数据来源 | 处理方式 |
| --- | --- | --- |
| 本地规则 | 内置笔记和指标 | 按关键词选择技能，通过 MCP 并行检索和计算 |
| 本地模型 | 内置笔记和指标 | Qwen3 选择技能和证据，生成后续研究建议，数值仍由工具计算 |
| 联网调研 | Tavily 网页摘要 | 用户批准后调用模型和搜索服务，核对不同网站中相同的原文摘录 |

跨年查询会按年份拆分指标任务，与笔记检索并行执行。任务页可展开「子任务与依赖」，查看每轮使用的检索词、工具和汇总关系。启用方案记忆后，相同问题可以复用上一次成功的检索词和技能。

检索或引文核验失败时，工作流最多改写一次查询。证据仍然不足时停止生成报告。可在 [API 文档](docs/api.md) 查看任务状态和重试条件。

服务面向可信的单用户环境，任务和报告以明文保存。请保持本机访问，配置外部服务前阅读[数据存储与访问说明](docs/configuration.md#存储与访问)。

## 开发

后端使用 FastAPI、LangGraph 和 SQLite，前端使用 React 与 TypeScript。参阅[架构说明](docs/architecture.md)了解工具权限、引用检查和任务恢复。参阅[评测基线](evaluations/README.md)查看数据集、逐题排名和复现命令。

## 许可证

[MIT](LICENSE) © 2026 huihou
