#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${QWEN_PATH:?Set QWEN_PATH to a local Qwen3 directory}"
export HF_HUB_OFFLINE=1
export CUDA_VISIBLE_DEVICES="${CUDA_VISIBLE_DEVICES:-0}"
"${QWEN_PYTHON:-.venv-qwen/bin/python}" -m uvicorn app.qwen:app --host 127.0.0.1 --port 18732 &
worker=$!
api=""
cleanup() {
  if [[ -n "$api" ]]; then kill "$api" 2>/dev/null || true; fi
  kill "$worker" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..120}; do
  kill -0 "$worker"
  if curl --noproxy '*' -fs 127.0.0.1:18732/health >/dev/null; then
    DEEPWORK_LOCAL=1 .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 18731 &
    api=$!
    wait -n "$api" "$worker"
    exit $?
  fi
  sleep 1
done
echo 'Local model did not start within 120s' >&2
exit 1
