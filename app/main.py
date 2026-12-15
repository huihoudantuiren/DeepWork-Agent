import asyncio
import json
import os
import sqlite3
import uuid
from contextlib import asynccontextmanager, closing
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from langgraph.graph import END
from pydantic import BaseModel, Field

from app import local
from app.client import connect
from app.report import ROOT
from app.workflow import compile_graph

ROOT.mkdir(exist_ok=True, parents=True)


def db():
    return sqlite3.connect(ROOT / "tasks.db", timeout=5)


def read(uid):
    with closing(db()) as conn:
        row = conn.execute("select body from jobs where id=?", (uid,)).fetchone()
    if not row:
        raise HTTPException(404, "任务不存在")
    return json.loads(row[0])


def save(job, status, event):
    job["status"] = status
    job["events"].append(dict(name=event, at=datetime.now(timezone.utc).isoformat()))
    with closing(db()) as conn, conn:
        conn.execute(
            "insert into jobs values(?,?) on conflict(id) do update set body=excluded.body",
            (job["id"], json.dumps(job, ensure_ascii=False)),
        )


def ready():
    return all(os.getenv(k) for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "TAVILY_API_KEY"))


async def execute(app, uid):
    job = read(uid)

    def checkpoint(name, state):
        job["state"] = state
        status = "running"
        if state["cursor"] == END:
            status = "done" if name == "export" else "insufficient"
        save(job, status, name)

    try:
        async with app.state.limit:
            graph = compile_graph(app.state.call, checkpoint)
            await graph.ainvoke(job["state"], {"recursion_limit": 14})
    except Exception as exc:
        save(job, "failed", type(exc).__name__)


def launch(app, job):
    save(job, "running", "start")
    task = asyncio.create_task(execute(app, job["id"]))
    app.state.tasks.add(task)
    task.add_done_callback(app.state.tasks.discard)


@asynccontextmanager
async def lifespan(app):
    with closing(db()) as conn, conn:
        conn.execute("create table if not exists jobs(id text primary key,body text)")
        pending = [
            json.loads(row[0])
            for row in conn.execute(
                "select body from jobs where json_extract(body,'$.status')='running'"
            )
        ]
    async with connect() as (call, schemas):
        app.state.call, app.state.schemas = call, schemas
        app.state.tasks = set()
        app.state.limit = asyncio.Semaphore(3)
        for job in pending:
            launch(app, job)
        try:
            yield
        finally:
            tasks = list(app.state.tasks)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


app = FastAPI(title="DeepWork Agent", lifespan=lifespan)


class Request(BaseModel):
    goal: str = Field(min_length=2, max_length=300, pattern=r"\S")
    online: bool = False
    local: bool = False


@app.get("/api/info")
async def info():
    return {"local_model": await local.available(), "online": ready(), "tools": app.state.schemas}


@app.get("/api/jobs")
async def history():
    with closing(db()) as conn:
        return [
            dict(id=i, goal=g, status=s)
            for i, g, s in conn.execute(
                "select id,json_extract(body,'$.state.goal'),json_extract(body,'$.status') from jobs order by rowid desc limit 30"
            )
        ]


@app.post("/api/jobs")
async def create(req: Request):
    if req.local and req.online:
        raise HTTPException(422, "本地推理与联网调研互斥")
    name = await local.available() if req.local else None
    if req.local and not name:
        raise HTTPException(409, "本地模型未就绪")
    if req.online and not ready():
        raise HTTPException(409, "未配置在线服务")
    uid = uuid.uuid4().hex
    job = dict(
        id=uid,
        state=dict(id=uid, goal=req.goal, online=req.online, local_model=name, cursor="plan"),
        events=[],
    )
    if req.online:
        save(job, "approval", "approval")
    else:
        launch(app, job)
    return job


@app.get("/api/jobs/{uid}")
async def get_job(uid: str):
    return read(uid)


@app.post("/api/jobs/{uid}/{action}")
async def resume(uid: str, action: Literal["approve", "retry"]):
    job = read(uid)
    if (action, job["status"]) not in (("approve", "approval"), ("retry", "failed")):
        raise HTTPException(409, "任务状态已变化")
    launch(app, job)
    return job


@app.get("/api/jobs/{uid}/events")
async def events(uid: str):
    read(uid)

    async def stream():
        seen = 0
        while True:
            job = read(uid)
            if len(job["events"]) != seen:
                seen = len(job["events"])
                yield f"data: {json.dumps(job, ensure_ascii=False)}\n\n"
            if job["status"] != "running":
                return
            await asyncio.sleep(0.2)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"X-Accel-Buffering": "no", "Cache-Control": "no-cache"},
    )


@app.get("/api/jobs/{uid}/files/{ext}")
async def download(uid: str, ext: Literal["pdf", "xlsx"]):
    if read(uid)["status"] != "done":
        raise HTTPException(409)
    return FileResponse(ROOT / uid / f"report.{ext}", filename=f"deepwork-{uid[:8]}.{ext}")


app.mount("/", StaticFiles(directory="frontend/dist", html=True, check_dir=False))
