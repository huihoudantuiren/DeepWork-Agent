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
