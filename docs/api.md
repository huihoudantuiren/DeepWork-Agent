# HTTP API

默认地址为 `http://127.0.0.1:8000`。使用 `scripts/local.sh` 启动时改用端口 18731。交互式接口文档位于 `/docs`。

## 创建任务并下载报告

以下命令使用 curl 和 Python 3。事件流在任务离开运行状态时结束。

```sh
base=http://127.0.0.1:8000
job=$(curl -fsS "$base/api/jobs" -H 'Content-Type: application/json' \
  -d '{"goal":"对比 2025 年咖啡门店规模和同比增长"}' |
  python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
curl -fsSN "$base/api/jobs/$job/events"
curl -fsS "$base/api/jobs/$job/files/pdf" -o report.pdf
```

`goal` 长度为 2 到 300 个字符，至少含一个非空白字符。可选布尔字段 `local` 和 `online` 默认为 false，同时开启会返回 HTTP 422。所选服务未配置或本地模型进程不可用时，创建任务返回 HTTP 409。

## 路由

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/info` | 查看模型、联网配置状态及 MCP 工具定义 |
| GET | `/api/jobs` | 按创建时间倒序返回最近 30 个任务 |
| POST | `/api/jobs` | 创建任务，返回任务 ID、状态和初始快照 |
| GET | `/api/jobs/{id}` | 获取任务状态、工作流数据和事件记录 |
| GET | `/api/jobs/{id}/events` | 通过 SSE 读取完整任务快照，多个事件可合并在一次更新中 |
| POST | `/api/jobs/{id}/approve` | 批准处于 `approval` 状态的联网任务 |
| POST | `/api/jobs/{id}/retry` | 从最近一次快照重试 `failed` 任务 |
| GET | `/api/jobs/{id}/files/{ext}` | 下载 `done` 任务的 `pdf` 或 `xlsx` 文件 |

本地任务直接进入 `running`。联网任务在批准后才会把查询交给模型和搜索服务，批准后需重新连接事件流。证据不足时状态为 `insufficient`，请修改查询并新建任务。访问不存在的任务返回 HTTP 404，状态不允许的操作返回 HTTP 409。

## 重复提交与运行参数

`POST /api/jobs` 接受可选的 `Idempotency-Key` 请求头，长度为 1 至 128 个字符。在同一服务的数据目录中，使用同一键重发相同参数会返回原任务的当前快照。不同参数返回 409。键随任务保存，没有自动过期时间。请为每次独立研究生成新键。

| JSON 字段 | 默认值 | 行为 |
| --- | --- | --- |
| `remember` | false | 本地任务保存并复用完全相同问题的最近成功检索词和技能。联网任务传 true 会返回 422 |
| `neural` | true | 本地模型模式使用 Qwen3 向量和重排。设为 false 可保留模型选技能和摘录，关闭神经检索 |
| `max_calls` | 8 | 联网模型和搜索共享的调用次数上限，允许 1 至 12。失败的外部请求也占用额度 |

任务快照的 `state.plan` 给出当前轮的依赖图，`state.trace` 按轮次列出已完成的子任务、输入和工具。历史方案命中时，`state.remembered` 包含复用的检索词与技能。联网任务的 `calls_used` 表示上次保存状态时已预留的调用次数。用尽预算后需用新键提交新任务，重试原任务不会重置额度。
