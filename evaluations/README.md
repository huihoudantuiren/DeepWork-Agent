# 检索与排序基线

基线对应 [0a28083](https://github.com/huihoudantuiren/DeepWork-Agent/commit/0a28083) 的检索策略。排序评测通过同一套词法排序函数读取独立语料，应用默认数据保持不变。

| 评测 | 输入 | 度量 |
| --- | --- | --- |
| [行业检索](benchmark.py) | 内置六条笔记，90 个模板问题与 10 个域外问题 | 行业级 Recall@5、正确拒答数 |
| [单篇排序](baseline.py) | [24 条模拟资料](fixtures/ranking.json)，每条对应一个直接问题和一个改写问题 | Hit@1、MRR@5、Recall@5 |
| [端到端](agent.py) | 7 个任务，临时数据库与真实 MCP 服务 | 结果状态、行数、摘要、引用、重试与文件可用性 |

## 单篇排序

每个行业有八条候选资料，每题只有一个目标。检索输入只包含资料标题和正文。标签由构造问题时指定，没有经过独立标注。问题共 48 个，均有答案。每个问题等权，Hit@1 衡量目标排在第一位的比例，MRR@5 为前五名内目标排名倒数的平均值，未命中记零。Recall@5 衡量目标进入前五的比例。

| 阶段 | Hit@1 | MRR@5 | Recall@5 |
| --- | ---: | ---: | ---: |
| BM25Plus 与词项余弦融合 | 72.92% | 0.7361 | 75.00% |
| 扩展至同行业全部候选 | 75.00% | 0.7948 | 89.58% |
| 融合 Qwen3 向量排名 | 75.00% | 0.8233 | 95.83% |
| Qwen3 对前五条重排 | 91.67% | 0.9375 | 95.83% |

重排只改变前五条的顺序。直接问题首位命中从 24/24 降至 23/24，改写问题从 12/24 升至 21/24。该结果仅描述这批模拟样本，不能外推至其他语料或真实用户。

[基线文件](baseline.json)按资料顺序编号 N1 至 N24，排名 0 表示未进入前五。N16 的异地灾备与 N24 的赠饮问题在改写后未进入候选前五，重排无法找回。N14 的折旧改写问题和 N22 的会员直接问题最终均排在第二。

## 复现

在项目根目录完成 [依赖安装](../README.md#快速开始) 后运行以下命令。默认只跑 CPU 阶段。CI 检查 CPU 指标与两个问题分组的下限，评测集哈希不一致时停止比较。

```sh
uv run --frozen python -m evaluations.benchmark
uv run --frozen python -m evaluations.baseline
uv run --frozen python -m evaluations.agent
```

按[本地推理配置](../docs/configuration.md#本地-gpu-推理)启动模型，再从另一终端运行完整对照。输出路径必须是新文件，避免覆盖已有记录。

```sh
DEEPWORK_LOCAL=1 uv run --frozen python -m evaluations.baseline --local --output /tmp/deepwork-ranking.json
DEEPWORK_LOCAL=1 uv run --frozen python -m evaluations.agent --local
```

GPU 参考环境使用 RTX 3090、BF16、Qwen3-0.6B、PyTorch 2.9.1 和 Transformers 4.57.3。模型文件 model.safetensors 的 SHA-256 为 `f47f71177f32bcd101b7573ec9171e6a57f4f4d31148d38e382306f42996874b`。模型或算子版本变化可能改变相近分数的顺序。GPU 结果不作为默认 CI 门禁。
