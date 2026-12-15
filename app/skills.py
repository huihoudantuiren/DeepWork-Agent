"""Discover local SKILL.md manifests on every plan. Only load selected resources."""

from pathlib import Path

import yaml
from pydantic import BaseModel, Field

ROOT = Path("skills")


class Manifest(BaseModel):
    name: str = Field(pattern="^[a-z][a-z0-9_-]{0,39}$")
    description: str = Field(min_length=1, max_length=100)
    keywords: str = Field(max_length=160)
    resources: list[str] = Field(default_factory=list, max_length=3)


def catalog():
    result = {}
    for p in sorted(ROOT.glob("*/SKILL.md")):
        if p.is_symlink() or p.parent.is_symlink():
            continue
        with p.open(encoding="utf8") as f:
            if next(f).strip() != "---":
                raise ValueError(p.name)
            lines = []
            for line in f:
                if line.strip() == "---":
                    break
                lines.append(line)
            else:
                raise ValueError("missing end of manifest")
        spec = Manifest.model_validate(yaml.safe_load("".join(lines)))
        if spec.name != p.parent.name:
            raise ValueError("skill name mismatch")
        result[spec.name] = spec.model_dump(exclude={"resources"})
    if not result:
        raise ValueError("empty catalog")
    return result


def load(name):
    if name not in catalog():
        raise ValueError("unknown skill")
    folder = ROOT / name
    _, header, body = (folder / "SKILL.md").read_text().split("---", 2)
    manifest = Manifest.model_validate(yaml.safe_load(header))
    for filename in manifest.resources:
        path = (folder / filename).resolve()
        if (
            not path.is_relative_to(folder.resolve())
            or path.suffix != ".md"
            or path.stat().st_size > 4096
        ):
            raise ValueError("invalid skill resource")
        body += "\n" + path.read_text()
    if len(body) > 1800:
        raise ValueError("skill context limit")
    return body
