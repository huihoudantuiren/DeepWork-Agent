"""Optional single-GPU inference worker. Run separately from the API."""

import os
from pathlib import Path
from threading import Lock

import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer

path = Path(os.environ["QWEN_PATH"]).resolve(strict=True)
tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
model = (
    AutoModelForCausalLM.from_pretrained(path, local_files_only=True, dtype=torch.bfloat16)
    .to("cuda")
    .eval()
)
app = FastAPI()
lock = Lock()


class Prompt(BaseModel):
    task: str = Field(max_length=4000)
    choices: list[str] = Field(default_factory=list, max_length=9)


@app.get("/health")
def health():
    return {"model": path.name, "gpu": torch.cuda.get_device_name()}


@app.post("/infer")
@torch.inference_mode()
def infer(req: Prompt):
    prompt = req.task
    if req.choices:
        prompt += "\n" + "\n".join(f"{i}. {c[:256]}" for i, c in enumerate(req.choices, 1))
        prompt += "\n只输出最合适的选项编号。"
    text = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}],
        tokenize=False,
        add_generation_prompt=True,
        enable_thinking=False,
    )
    with lock:
        inputs = tokenizer(text, return_tensors="pt", add_special_tokens=False).to(model.device)
        size = inputs.input_ids.shape[1]
        if req.choices:
            # Constrain the next token to the available one-digit choices.
            ids = [tokenizer.convert_tokens_to_ids(str(i + 1)) for i in range(len(req.choices))]
            logits = model(**inputs, logits_to_keep=1).logits[0, -1, ids]
            return {"index": int(logits.argmax()), "tokens": size + 1}
        out = model.generate(**inputs, max_new_tokens=64, do_sample=False)
        return {
            "text": tokenizer.decode(out[0, size:], skip_special_tokens=True).strip(),
            "tokens": out.shape[1],
        }
