# DeepWork Agent · 可核验的研究工作台

输入研究目标，跟踪检索与计算过程，下载带引用的 PDF 和 Excel。重点演示如何在工具报错、证据不足、服务重启时控制 Agent 的行为。

[面试演示与追问](docs/interview.md) · [示例 PDF](docs/sample.pdf) · [示例工作簿](docs/sample.xlsx) · [检索实验](evaluations/results.json)

## 两分钟上手

准备 Python 3.12、uv、Node.js 22。所有命令在仓库根目录执行。

```sh
uv sync --frozen --python 3.12
npm ci --prefix frontend
npm run build --prefix frontend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 http://127.0.0.1:8000 ，接口文档在 /docs 。也可以用 Docker Compose 启动。

```sh
docker compose up --build
```

- 输入「对比 2025 年比亚迪、蔚来和小鹏的销量与同比增速」查看图表、引文和工作簿。
- 输入「电动车增长」观察首轮检索为空、查询改写和再次检索。
- 输入「半导体行业」观察拒答，确认无文件可下载。

**演示模式使用人工构造数据**，所有数字和研究笔记均为模拟内容，不应作为商业依据。内库支持新能源汽车、云计算、咖啡三个领域的 2024 / 2025 年数据，未指定年份时选择 2025。目标是按公司和年份做有限范围的样本比较。自然语言匹配基于关键词，无法可靠识别否定条件或所有范围外问题。

## 本地 GPU 推理

已有 Qwen3-0.6B 的完整 Transformers 权重时，可以让工作台直接使用本机 GPU。先完成上面的依赖安装和前端构建。在支持 BF16 的 CUDA 环境中执行以下命令。模型独立环境只需初始化一次。

```sh
uv venv --python 3.12 .venv-qwen
uv pip install --python .venv-qwen/bin/python torch==2.9.1 transformers==4.57.3 fastapi uvicorn
QWEN_PATH=/path/to/Qwen3-0.6B CUDA_VISIBLE_DEVICES=0 scripts/local.sh
```

可用 QWEN_PYTHON 指向已有推理环境的 Python。打开 http://127.0.0.1:18731 ，确认首页显示模型名并选择「本地模型」。脚本同时启动 18732 端口的推理进程，只绑定回环地址，Ctrl+C 结束。模型和分词器从磁盘加载，无需搜索密钥。模型权重不在仓库内。

API 请求传入 `{"goal":"分析云计算收入增长","local":true}`。推理进程用下一词的 logits 在候选编号间选择技能和证据，原文由代码按编号提取，再由模型自由生成追问。界面把追问与核验过的结论分开。模型没有权限改写数值，也不参与同比计算。模型不可用时，显式请求本地推理会报错。未指定 local 的请求仍可使用规则模式。

## 配置在线模式

复制 .env.example 为 .env，填写 LLM_BASE_URL（含 /v1 等实际前缀）、LLM_API_KEY、LLM_MODEL、TAVILY_API_KEY。模型端点需要兼容 Chat Completions、JSON object 和 usage.total_tokens。使用 Compose，或在启动 uvicorn 前通过 shell 导出这四个变量。不要提交密钥。

联网任务先进入审批状态。允许后，模型选择技能并产生检索词，Tavily 提供网页摘要，模型筛选原文并返回带编号的摘录。审核节点逐条匹配来源和引文。失败时最多改写一次。在线报告不混入模拟指标。原文匹配只能验证摘录出处，不能证明事实真实或资料完整。联机链路有模拟测试，尚未用真实付费服务验收。

## 工作流

```mermaid
flowchart LR
 A[提交] --> B{联网?}
 B -->|是| H[人工批准] --> P[规划与技能选择]
 B -->|否| P
 P --> R[检索]
 R -->|本地| M[MCP 笔记和指标并行]
 R -->|在线| T[Tavily]
 M --> W[整理证据]
 T --> W
 W --> V{引文核对}
 V -->|通过| E[PDF 和 Excel]
 V -->|不足| Q{已重试?}
 Q -->|否| R
 Q -->|是| F[拒答]
```

| 位置 | 设计选择 |
|---|---|
| app/workflow.py | LangGraph 条件边，固定角色与工具权限。模型可选择检索词和技能，不能任意改写执行图。空检索可直接重规划，整图最多 14 步。 |
| app/client.py、tools.py | 官方 MCP SDK stdio 会话，启动时发现工具及 Schema。只读工具按角色放行，单次调用超时 10 秒，超时或工具报错再试一次。 |
| app/retrieval.py | 中文二元字符组、BM25Plus、二值词项余弦相似度、RRF 融合，结合行业和年份筛选。没有使用神经向量模型。 |
| skills/ | 先读 YAML 元数据，选中后加载技能正文用于在线筛选。离线模式按关键词选择，并按技能调整摘要顺序。 |
| app/main.py | FastAPI 和 SSE。每个节点写入 SQLite 快照、下一节点及事件时间，重启接续 running 任务，失败任务可手动重试。 |
| app/report.py | 受控计算和渲染，临时文件逐个原子替换，任务完成后才开放下载。没有开放模型生成代码的执行权限。 |

单机单用户原型，请仅在可信本地环境运行，保持单个 uvicorn worker。任务历史和检索片段以明文保存在 runtime/。没有多租户认证、分布式锁、任意 Python 沙箱或长期语义记忆。在线请求在崩溃恢复时可能重复计费。上下文用输入字节上限、摘要长度和累计 usage 做保守限制，非严格费用配额。

## 验证和评估

```sh
uv run python -m pytest -q
uv run ruff check app tests evaluations
uv run python -m evaluations.benchmark
``

## 许可证

[MIT License](LICENSE) © 2026 Chao Liu
