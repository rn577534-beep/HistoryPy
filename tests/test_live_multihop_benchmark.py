import importlib.util
from pathlib import Path

_MODULE_PATH = Path(__file__).parents[1] / "benchmarks" / "benchmark_live_multihop.py"
_SPEC = importlib.util.spec_from_file_location("historypy_live_multihop_benchmark", _MODULE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
assert _SPEC is not None and _SPEC.loader is not None
_SPEC.loader.exec_module(_MODULE)
canonical_url = _MODULE.canonical_url
score_candidates = _MODULE.score_candidates


def test_url_normalization_removes_fragment_and_trailing_slash_only():
    assert canonical_url("HTTPS://Example.org/path/#section") == "https://example.org/path"
    assert canonical_url("https://example.org/a?x=1") == "https://example.org/a?x=1"


def test_metrics_require_and_use_researcher_supplied_source_ids():
    class Candidate:
        def __init__(self, provider, external_id, url):
            self.record = type("Record", (), {
                "provider": provider, "external_id": external_id, "url": url
            })()

    row = {
        "gold_urls": set(),
        "gold_ids": {"Archive:42"},
    }
    candidates = [
        Candidate("Archive", "42", "https://archive.example/doc"),
        Candidate("Archive", "43", "https://archive.example/other"),
    ]
    result = score_candidates(candidates, row, 10)
    assert result["recall@10"] == 1.0
    assert result["mrr@10"] == 1.0


def test_metrics_do_not_claim_relevance_for_unlabelled_results():
    class Candidate:
        record = type("Record", (), {
            "provider": "Archive", "external_id": "unknown",
            "url": "https://archive.example/unlabelled"
        })()

    result = score_candidates([Candidate()], {
        "gold_urls": {"https://archive.example/gold"},
        "gold_ids": set(),
    }, 10)
    assert result["recall@10"] == 0.0
    assert result["mrr@10"] == 0.0
