"""Optional single-GPU inference worker. Run separately from the API."""

import os
from pathlib import Path
from threading import Lock

import torch
from fastapi import FastAPI
from pydantic import BaseModel, Field
from transformers import AutoModelForCausalLM, AutoTokenizer

path = Path(os.environ["QWEN_PATH"]).resolve(strict=True)
tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True, padding_side="left")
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


class RankRequest(BaseModel):
    query: str = Field(max_length=400)
    documents: list[str] = Field(min_length=1, max_length=8)


@app.post("/rank")
@torch.inference_mode()
def rank(req: RankRequest):
    """Mean-pool Qwen hidden states, then score query/document pairs jointly."""
    docs = [d[:512] for d in req.documents]

    def batch(texts):
        return tokenizer(
            texts, padding=True, truncation=True, max_length=768, return_tensors="pt"
        ).to(model.device)

    with lock:
        inputs = batch([req.query, *docs])
        hidden = model.model(**inputs, use_cache=False).last_hidden_state.float()
        mask = inputs.attention_mask.unsqueeze(-1)
        vectors = torch.nn.functional.normalize((hidden * mask).sum(1) / mask.sum(1), dim=-1)
        sims = (vectors[1:] @ vectors[0]).tolist()
        order = sorted(range(len(docs)), key=lambda i: -sims[i])
        # Input order comes from the lexical retriever.
        pool = sorted(order, key=lambda i: -(1 / (60 + i) + 1 / (60 + order.index(i))))[:5]
        prompts = [
            tokenizer.apply_chat_template(
                [
                    {
                        "role": "user",
                        "content": f"材料是否与问题相关？只回答是或否。问题：{req.query}\n材料：{docs[i]}",
                    }
                ],
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
            for i in pool
        ]
        pairs = batch(prompts)
        logits = model(**pairs, use_cache=False, logits_to_keep=1).logits[:, -1]
        ids = [tokenizer.encode(t, add_special_tokens=False)[0] for t in ("否", "是")]
        relevance = logits[:, ids].float().softmax(-1)[:, 1].tolist()
        ranked = sorted(range(len(pool)), key=lambda k: -relevance[k])
        return {
            "indices": [pool[k] for k in ranked],
            "dense": sims,
            "relevance": [relevance[k] for k in ranked],
            "tokens": int(inputs.attention_mask.sum() + pairs.attention_mask.sum()),
        }
