# 运行配置

默认模式只读取仓库内的 CSV 和 JSON。按照 [快速开始](../README.md#快速开始) 在仓库根目录完成安装。以下 GPU 和联网选项可独立启用，每个任务只能使用一种模式。

## 本地 GPU 推理

已有 Qwen3-0.6B 的完整 Transformers 权重时，可以让工作台直接使用本机 GPU。先完成依赖安装和前端构建。在支持 BF16 的 CUDA 环境中执行以下命令。模型独立环境只需初始化一次。

```sh
uv venv --python 3.12 .venv-qwen
uv pip install --python .venv-qwen/bin/python torch==2.9.1 transformers==4.57.3 fastapi uvicorn
QWEN_PATH=/path/to/Qwen3-0.6B CUDA_VISIBLE_DEVICES=0 scripts/local.sh
```

可用 `QWEN_PYTHON` 指向已有推理环境的 Python。打开 http://127.0.0.1:18731 ，确认首页显示模型名并选择「本地模型」。脚本同时启动 18732 端口的推理进程，只绑定回环地址，Ctrl+C 结束。模型和分词器从磁盘加载，无需搜索密钥。模型权重不在仓库内。

API 请求传入 `{"goal":"分析云计算收入增长","local":true}`。推理进程用下一词的 logits 在候选编号间选择技能和证据，原文由代码按编号提取，再由模型生成后续研究建议。界面单独显示研究建议。模型没有权限改写数值，也不参与同比计算。模型不可用时，显式请求本地推理会报错。未指定 `local` 和 `online` 的请求仍可使用规则模式。

## 配置在线模式

复制 `.env.example` 为 `.env`，填写 LLM_BASE_URL（含 /v1 等实际前缀）、LLM_API_KEY、LLM_MODEL、TAVILY_API_KEY。模型端点需要兼容 Chat Completions、JSON object 和 usage.total_tokens。使用 Compose，或在启动 uvicorn 前通过 shell 导出这四个变量。不要提交密钥。

联网任务先进入审批状态。允许后，模型选择技能并产生检索词，Tavily 提供网页摘要，模型筛选原文并返回带编号的摘录。审核节点逐条匹配来源和引文。失败时最多改写一次。在线报告不混入模拟指标。原文匹配只能验证摘录出处，不能证明事实真实或资料完整。自动化测试使用模型和搜索服务替身，无法验证第三方账号、额度或接口兼容性。

## 存储与访问

保持单个 Uvicorn worker。服务没有用户认证或任务隔离，仅适用于可信的本地环境。不要将 API 或推理端口直接暴露到公网。

任务、检索片段和报告默认以明文保存在 `runtime/`。可在启动前设置 `DEEPWORK_HOME` 指向可写的数据目录。Compose 使用名为 `work` 的卷。备份时先停止服务，再复制整个目录，保留数据库与报告之间的对应关系。

## MCP 进程隔离

在允许创建用户命名空间的 Linux 主机上安装 Bubblewrap，启动 API 时设置 `DEEPWORK_SANDBOX=1`。两个 stdio 工具进程分别运行在独立命名空间中，清空继承环境，挂载只读的 Python 环境、系统库、应用模块和样本数据，临时目录使用 tmpfs。请把密钥和私人数据放在这些挂载目录之外。隔离启动失败会中止服务，默认不启用。此选项仅覆盖两个内置工具进程，不隔离 GPU 推理或 API 进程，也不提供执行任意生成代码的接口。

## 添加技能

在 `skills/<name>/SKILL.md` 中编写 YAML 头和 Markdown 指令。目录名与 name 必须一致，使用小写字母开头，后续可包含数字、连字符或下划线。每次规划时重新扫描，无需重启。只有选中技能才读取资源文件。

```md
---
name: pricing
description: 价格变化分析
keywords: "价格,定价"
resources: [method.md]
---
区分单价和收入变化。
```

若填写 resources，请在同一技能目录中创建对应的 Markdown 文件。最多引用三个文件，每个文件不超过 4096 字节，合并后的指令不超过 1800 个字符。注册技能只增加分析指令，不授予工具权限，也不会扩展内置数据覆盖范围。
