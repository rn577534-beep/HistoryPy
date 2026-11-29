import json

from historypy import HistoricalDataset, HistoricalDate, HistoricalEvent, HistoricalPlace
from historypy.cli import main
from historypy.io import save_dataset


def sample_dataset():
    return HistoricalDataset(
        events=(HistoricalEvent(
            "event-1", "Example event",
            HistoricalDate(earliest_year=1900, latest_year=1900, calendar="gregorian"),
            place_ids=("place-1",),
        ),),
        places=(HistoricalPlace(
            "place-1", "Example place", latitude=23.7, longitude=90.4,
        ),),
    )


def test_cli_validate_and_export_geojson(tmp_path, capsys):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)

    assert main(["validate", str(dataset_path)]) == 0
    assert "valid" in capsys.readouterr().out

    output = tmp_path / "places.geojson"
    assert main([
        "export", str(dataset_path), "--format", "geojson", "--output", str(output)
    ]) == 0
    assert '"FeatureCollection"' in output.read_text(encoding="utf-8")


def test_cli_export_html_and_audit(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)

    html_path = tmp_path / "report.html"
    assert main([
        "export", str(dataset_path), "--format", "html", "--output", str(html_path)
    ]) == 0
    assert "<!doctype html>" in html_path.read_text(encoding="utf-8")

    audit_path = tmp_path / "audit.json"
    assert main(["audit", str(dataset_path), "--output", str(audit_path)]) == 0
    assert '"total_evidence_links": 0' in audit_path.read_text(encoding="utf-8")


def test_cli_invalid_file_returns_error_code(tmp_path, capsys):
    missing = tmp_path / "missing.json"
    assert main(["validate", str(missing)]) == 2
    assert "error" in capsys.readouterr().err



def test_cli_evaluate_runs_comparable_retrieval_methods(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps([
        {"id": "q1", "query": "Example event", "relevant": ["event:event-1"]}
    ]), encoding="utf-8")
    output = tmp_path / "evaluation.json"

    assert main([
        "evaluate", str(dataset_path), str(cases_path),
        "--top-k", "5", "--bootstrap-samples", "200", "--output", str(output),
    ]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["query_count"] == 1
    assert {item["system"] for item in report["systems"]} == {
        "trigram", "bm25", "hybrid_rrf"
    }



def test_cli_dossier_writes_stepwise_markdown(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "historical-dossier.md"

    assert main([
        "dossier", str(dataset_path),
        "--title", "Example dossier",
        "--scope-note", "A defined research scope.",
        "--output", str(output),
    ]) == 0
    rendered = output.read_text(encoding="utf-8")
    assert "# Example dossier" in rendered
    assert "A defined research scope." in rendered
    assert "Example event" in rendered
    assert "Example place" in rendered
    assert "Interpretation protocol" in rendered



def test_cli_dossier_supports_structured_json_export(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "historical-dossier.json"

    assert main([
        "dossier", str(dataset_path), "--format", "json", "--output", str(output)
    ]) == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["title"] == "Historical dossier"
    assert report["chapters"][0]["event"]["title"] == "Example event"
    assert report["timeline"]["entries"][0]["record_id"] == "event-1"



def test_cli_integrated_research_without_network(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "integrated.md"

    assert main([
        "research", str(dataset_path), "Example event",
        "--variant", "bn=ঐতিহাসিক ঘটনা",
        "--no-external", "--no-source-check",
        "--output", str(output),
    ]) == 0
    rendered = output.read_text(encoding="utf-8")
    assert "Integrated historical research" in rendered
    assert "ঐতিহাসিক ঘটনা" in rendered
    assert "Historical dossier" in rendered


def test_cli_learn_creates_bengali_html_in_selected_order(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "learning.html"

    assert main([
        "learn", str(dataset_path), "event-1",
        "--language", "bn",
        "--section", "map",
        "--section", "timeline",
        "--output", str(output),
    ]) == 0
    rendered = output.read_text(encoding="utf-8")
    assert '<html lang="bn">' in rendered
    assert rendered.index('id="tab-map"') < rendered.index('id="tab-timeline"')
    assert "মানচিত্রে স্থান" in rendered
    assert "শেখার বিভাগসমূহ" in rendered
    assert "কোনো কুইজ বা পরীক্ষা অন্তর্ভুক্ত নেই।" in rendered


def test_cli_learn_supports_json_and_rejects_missing_event(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "learning.json"

    assert main([
        "learn", str(dataset_path), "event-1",
        "--format", "json", "--output", str(output),
    ]) == 0
    path = json.loads(output.read_text(encoding="utf-8"))
    assert len(path["learning_path"]) == 7
    assert path["assessment"]["locked"] is True

    assert main(["learn", str(dataset_path), "missing-event"]) == 2


def test_cli_learn_guided_mode_uses_previous_next_controls(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    save_dataset(sample_dataset(), dataset_path)
    output = tmp_path / "guided.html"

    assert main([
        "learn", str(dataset_path), "event-1",
        "--language", "bn", "--guided", "--output", str(output),
    ]) == 0
    rendered = output.read_text(encoding="utf-8")
    assert 'id="previous-section"' in rendered
    assert 'id="next-section"' in rendered
    assert 'aria-label="শেখার বিভাগসমূহ" hidden' in rendered
