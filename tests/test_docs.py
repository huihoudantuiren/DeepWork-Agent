"""Catch broken local links and unfinished Markdown code blocks in project guides."""

import re
from pathlib import Path

import pytest

GUIDES = [*Path(".").glob("*.md"), *Path("docs").glob("*.md"), Path("evaluations/README.md")]


@pytest.mark.parametrize("guide", GUIDES, ids=str)
def test_project_guide(guide):
    text = guide.read_text(encoding="utf-8")
    assert len(re.findall(r"^```", text, re.MULTILINE)) % 2 == 0
    for target in re.findall(r"\]\(([^)]+)\)", text):
        path = target.split("#", 1)[0]
        if path and not path.startswith(("https://", "http://")):
            assert (guide.parent / path).is_file(), target
