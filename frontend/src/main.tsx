import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  Layers,
  Plus,
  ArrowUpRight,
  Clock3,
  CheckCircle2,
  FileDown,
  Activity,
  Database,
  Globe2,
} from "lucide-react";
import "./style.css";

type Item = { id: string; goal: string; status: string };
type Job = {
  id: string;
  status: string;
  calls_used?: number;
  events: { name: string; at: string }[];
  state: {
    goal: string;
    online: boolean;
    local_model?: string;
    followup?: string;
    remembered?: { query?: string };
    max_calls?: number;
    trace?: {
      id: string;
      agent: string;
      tool: string;
      deps: string[];
      round: number;
      query: string;
    }[];
    query: string;
    skill: string;
    summary: string;
    tokens: number;
    rows?: {
      year: string;
      company: string;
      current: string;
      unit: string;
      growth: number;
    }[];
    notes?: { id: string; title: string; source: string }[];
    claims?: { id: string; quote: string }[];
  };
};
const names: Record<string, string> = {
  approval: "等待联网确认",
  start: "任务启动",
  plan: "规划任务",
  research: "检索与分析",
  replan: "改写查询",
  write: "整理证据",
  review: "核对引用",
  export: "导出文件",
  done: "已完成",
  running: "运行中",
  failed: "执行失败",
  insufficient: "证据不足",
};
const samples = [
  "对比 2025 年比亚迪、蔚来和小鹏的销量与同比增速",
  "分析 2024 到 2025 年云计算行业的收入增长",
  "对比 2025 年咖啡门店规模和同比增长",
];
function App() {
  const [items, setItems] = useState<Item[]>([]),
    [job, setJob] = useState<Job>(),
    [goal, setGoal] = useState(samples[0]),
    [localModel, setLocalModel] = useState(""),
    [remember, setRemember] = useState(false),
    [online, setOnline] = useState(false),
    [ready, setReady] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const refresh = () =>
    fetch("/api/jobs")
      .then((r) => r.json())
      .then(setItems);
  useEffect(() => {
    refresh();
    fetch("/api/info")
      .then((r) => r.json())
      .then((x) => {
        setReady(x.online);
        setLocalModel(x.local_model || "");
      })
      .catch(() => setError("服务连接失败"));
  }, []);
  useEffect(() => {
    if (job?.status !== "running") return;
    const stream = new EventSource("/api/jobs/" + job.id + "/events");
    stream.onmessage = (e) => {
      const j = JSON.parse(e.data);
      setJob(j);
      if (j.status !== "running") {
        stream.close();
        refresh();
      }
    };
    return () => stream.close();
  }, [job?.id, job?.status]);
  async function open(path = "", method = "POST") {
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/jobs" + path, {
        method,
        headers: { "Content-Type": "application/json" },
        body: path
          ? undefined
          : JSON.stringify({
              goal,
              online,
              remember: remember && !online,
              local: !!localModel && !online,
            }),
      });
      if (!res.ok) throw Error("请求失败，请检查任务或服务配置");
      setJob(await res.json());
      refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const state = job?.state,
    rows = state?.rows || [],
    peak = Math.max(1, ...rows.map((r) => +r.current));
  return (
    <div className="shell">
      <aside>
        <h2>
          <Layers />
          DeepWork
        </h2>
        <button
          className="new"
          onClick={() => {
            setJob(undefined);
            setGoal("");
            setError("");
          }}
        >
          <Plus />
          新建研究
        </button>
        <small>
          <Clock3 />
          最近任务
        </small>
        {items.map((i) => (
          <button
            className={"item " + (job?.id === i.id ? "active" : "")}
            key={i.id}
            onClick={() => open("/" + i.id, "GET")}
          >
            {i.goal}
          </button>
        ))}
        <footer>
          <Activity /> DeepWork Agent · v0.1
        </footer>
      </aside>
      <main>
        <header>
          研究工作台{" "}
          <span>
            {localModel
              ? localModel + " · 本地推理"
              : ready
                ? "已配置在线模型"
                : "本地规则 · 模拟数据"}
          </span>
        </header>
        {error && <p role="alert">{error}</p>}
        {!job ? (
          <section className="home">
            <label>DEEPWORK / RESEARCH</label>
            <h1>今天想研究什么？</h1>
            <p>比较年度指标，核对引用并导出研究报告。</p>
            <div className="composer">
              <textarea
                value={goal}
                maxLength={300}
                onChange={(e) => setGoal(e.target.value)}
                placeholder="输入研究目标，例如对比两年的新能源汽车销量"
              />
              <div className="row">
                <button
                  onClick={() => setOnline(false)}
                  className={!online ? "selected" : ""}
                >
                  <Database />
                  {localModel ? "本地模型" : "模拟内库"}
                </button>
                <button
                  disabled={!ready}
                  onClick={() => setOnline(true)}
                  className={online ? "selected" : ""}
                >
                  <Globe2 />
                  联网调研
                </button>
                <button
                  className="primary"
                  disabled={busy || goal.trim().length < 2}
                  onClick={() => open()}
                >
                  开始研究 <ArrowUpRight />
                </button>
              </div>
            </div>
            {!online && (
              <label className="memory">
                <input
                  type="checkbox"
                  checked={remember}
                  onChange={(e) => setRemember(e.target.checked)}
                />
                记住并复用相同问题的成功方案，重新检索数据
              </label>
            )}
            <h4>示例查询</h4>
            {samples.map((s, i) => (
              <button
                className="sample"
                key={s}
                onClick={() => {
                  setGoal(s);
                  setOnline(false);
                }}
              >
                <b>0{i + 1}</b>
                {s}
                <ArrowUpRight />
              </button>
            ))}
            <p className="hint">
              本地样本涵盖 2024、2025 年三个行业，默认查询 2025 年。
              {!ready && "联网调研需配置模型和搜索密钥。"}
            </p>
          </section>
        ) : (
          <section>
            <label>
              {state?.local_model && state.local_model + " · "}
              {state?.online ? "公开网页 · 摘录核验" : "模拟数据"} /{" "}
              {names[job.status]}
            </label>
            <h1>{state?.goal}</h1>
            {job.status === "approval" && (
              <article>
                本次任务将把问题发送给模型与 Tavily，搜索片段也将发送给模型。
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => open("/" + job.id + "/approve")}
                >
                  允许本次联网
                </button>
              </article>
            )}
            {job.status === "failed" && (
              <button
                className="primary"
                onClick={() => open("/" + job.id + "/retry")}
              >
                从断点重试
              </button>
            )}
            <div className="grid">
              <div>
                {state?.summary && (
                  <article>
                    <label>研究结论</label>
                    <h3>{state.summary}</h3>
                    {rows.map((r) => (
                      <div key={r.year + r.company} className="bar">
                        <span>
                          {r.year} {r.company}
                        </span>
                        <i>
                          <em
                            style={{ width: (+r.current / peak) * 100 + "%" }}
                          />
                        </i>
                        <strong>
                          {r.current}
                          {r.unit}
                        </strong>
                        <b>{r.growth}%</b>
                      </div>
                    ))}
                    {!!rows.length && (
                      <p className="hint">[M] 模拟样本 · 右侧为同比变化</p>
                    )}
                    {job.status === "done" && state.followup && (
                      <p>后续研究建议 · {state.followup}</p>
                    )}
                    {job.status === "done" && (
                      <div className="row">
                        {["pdf", "xlsx"].map((x) => (
                          <a
                            key={x}
                            href={"/api/jobs/" + job.id + "/files/" + x}
                          >
                            <FileDown />
                            下载 {x.toUpperCase()}
                          </a>
                        ))}
                      </div>
                    )}
                  </article>
                )}
                {job.status === "done" &&
                  state?.claims?.map((c) => {
                    const n = state.notes?.find((n) => n.id === c.id);
                    return (
                      <article key={c.id + c.quote}>
                        <b>
                          [{c.id}] {n?.title}
                        </b>
                        <p>{c.quote}</p>
                        {n?.source.startsWith("http") ? (
                          <a href={n.source} target="_blank" rel="noreferrer">
                            查看来源 ↗
                          </a>
                        ) : (
                          <small>{n?.source}</small>
                        )}
                      </article>
                    );
                  })}
              </div>
              <article>
                <h4>执行记录</h4>
                {job.events.map((e, i) => (
                  <div className="event" key={i}>
                    <CheckCircle2 />
                    {names[e.name] || e.name}
                    <time>{e.at.slice(11, 19)}</time>
                  </div>
                ))}
                <p className="hint">
                  UTC · {state?.tokens || 0} tokens
                  <br />
                  {state?.remembered?.query && (
                    <>
                      已复用历史方案
                      <br />
                    </>
                  )}
                  {state?.online && (
                    <>
                      外部调用 {job.calls_used || 0} / {state.max_calls || 8}
                      <br />
                    </>
                  )}
                  技能 {state?.skill || "待规划"}
                  <br />
                  检索词 {state?.query}
                </p>
                {!!state?.trace?.length && (
                  <details className="trace">
                    <summary>子任务与依赖 · {state.trace.length}</summary>
                    {state.trace.map((t) => (
                      <div key={t.round + "-" + t.id}>
                        <b>
                          {t.round} / {t.id} · {t.tool}
                        </b>
                        <small>
                          {t.agent} ·{" "}
                          {t.deps.length
                            ? "依赖 " + t.deps.join("、")
                            : "独立执行"}
                        </small>
                        <span>{t.query}</span>
                      </div>
                    ))}
                  </details>
                )}
              </article>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
