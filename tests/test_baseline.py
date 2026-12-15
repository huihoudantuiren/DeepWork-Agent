import asyncio
import json

import pytest

from evaluations import baseline
from evaluations.benchmark import run


def test_metrics_and_cutoff():
    assert baseline.metrics([1, 2, 5, 0]) == {"hit@1": 0.25, "mrr@5": 0.425, "recall@5": 0.75}
    assert baseline.position([{"id": i} for i in range(6)], 5) == 0


def test_reject_changed_fixture():
    with pytest.raises(ValueError, match="fixture changed"):
        baseline.compare({"fixture_sha256": "new"}, {"fixture_sha256": "old"})


def test_cpu_ranking_floor():
    reference = json.loads(baseline.REFERENCE.read_text())
    current = asyncio.run(baseline.evaluate())
    assert len(current["cases"]) == len(reference["cases"]) == 48
    for group, methods in baseline.compare(current, reference).items():
        for method, changes in methods.items():
            assert min(changes.values()) >= 0, (group, method, changes)


def test_retrieval_floor():
    reference = json.loads((baseline.ROOT / "results.json").read_text())
    result = run()
    for key in ("positive", "negative"):
        assert result[key] == reference[key]
    for method in ("one_pass", "with_rewrite"):
        for metric, score in reference[method].items():
            assert result[method][metric] >= score, (method, metric)
