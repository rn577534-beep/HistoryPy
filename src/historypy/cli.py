"""Command-line tools for validating and exporting HistoryPy datasets."""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from historypy.io import load_dataset
from historypy.research import (
    HistoricalResearchWorkflow,
    LearningPreferences,
    LiveHistoricalResearchEngine,
    LiveMultiHopResearchEngine,
    LiveQueryVariant,
    ResearchQueryVariant,
    SourceDocumentReader,
    audit_citation_completeness,
    build_historical_dossier,
    build_multilingual_semantic_index,
    create_learning_path,
    find_evidence_passages,
    render_historical_dossier,
    render_integrated_research_report,
    render_learning_path_html,
    run_retrieval_benchmark,
)
from historypy.research.visualization import (
    render_visualization_html,
    timeline_visualization_data,
    to_geojson,
    to_graphviz_dot,
)


def _write_output(content: str, output: Path | None) -> None:
    if output is None:
        sys.stdout.write(content)
        if not content.endswith("\n"):
            sys.stdout.write("\n")
    else:
        output.write_text(content + ("" if content.endswith("\n") else "\n"), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="historypy",
        description="Validate, audit, and export evidence-aware historical datasets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    live = subparsers.add_parser("live", help="search live public sources without a local dataset")
    live.add_argument("question")
    live.add_argument("--variant", action="append", default=[], metavar="LANG=TEXT")
    live.add_argument("--limit", type=int, default=10, help="results per provider")
    live.add_argument("--max-results", type=int, default=30)
    live.add_argument("--inspect-top", type=int, default=0, help="inspect this many original source URLs")
    live.add_argument("--multi-hop", action="store_true", help="search explicit sub-questions as separate hops")
    live.add_argument("--max-hops", type=int, default=6, help="maximum multi-hop queries (1..8)")
    live.add_argument("--output", type=Path)

    validate = subparsers.add_parser("validate", help="validate a dataset JSON file")
    validate.add_argument("dataset", type=Path)

    audit = subparsers.add_parser("audit", help="audit citation traceability")
    audit.add_argument("dataset", type=Path)
    audit.add_argument("--output", type=Path)

    dossier = subparsers.add_parser("dossier", help="organize a dataset into a stepwise historical dossier")
    dossier.add_argument("dataset", type=Path)
    dossier.add_argument("--title", default="Historical dossier")
    dossier.add_argument("--scope-note", default="")
    dossier.add_argument("--exclude-indeterminate-dates", action="store_true")
    dossier.add_argument("--format", choices=("markdown", "json"), default="markdown")
    dossier.add_argument("--output", type=Path)

    learn = subparsers.add_parser("learn", help="create a learner-controlled seven-part history study experience")
    learn.add_argument("dataset", type=Path)
    learn.add_argument("event_id", help="ID of the event to study")
    learn.add_argument("--section", action="append", choices=("story", "mystery", "map", "timeline", "elsewhere", "storyboard", "evidence"), default=[], help="preferred section order; repeat to choose a route")
    learn.add_argument("--language", choices=("bn", "en"), default="en")
    learn.add_argument("--study-minutes", type=int, default=23)
    learn.add_argument("--guided", action="store_true", help="use sequential previous/next navigation instead of free section switching")
    learn.add_argument("--format", choices=("html", "json"), default="html")
    learn.add_argument("--output", type=Path, help="output file; defaults to stdout")

    research = subparsers.add_parser("research", help="run integrated multilingual historical research")
    research.add_argument("dataset", type=Path)
    research.add_argument("question")
    research.add_argument("--variant", action="append", default=[], metavar="LANG=TEXT", help="researcher-supplied translated/transliterated query; repeatable")
    research.add_argument("--no-external", action="store_true")
    research.add_argument("--no-source-check", action="store_true")
    research.add_argument("--semantic-model", help="optional multilingual sentence-transformers model; requires historypy[semantic]")
    research.add_argument("--title", default="Historical research dossier")
    research.add_argument("--scope-note", default="")
    research.add_argument("--format", choices=("markdown", "json"), default="markdown")
    research.add_argument("--output", type=Path)

    evaluate = subparsers.add_parser("evaluate", help="compare retrieval methods on reviewed relevance judgments")
    evaluate.add_argument("dataset", type=Path)
    evaluate.add_argument("cases", type=Path, help="JSON file containing reviewed query cases")
    evaluate.add_argument("--top-k", type=int, default=10)
    evaluate.add_argument("--bootstrap-samples", type=int, default=2000)
    evaluate.add_argument("--seed", type=int, default=2026)
    evaluate.add_argument("--semantic-model", help="optional embedding model; adds semantic and semantic-hybrid systems")
    evaluate.add_argument("--output", type=Path, required=True)

    export = subparsers.add_parser("export", help="export a visualization artifact")
    export.add_argument("dataset", type=Path)
    export.add_argument("--format", choices=("geojson", "graphviz", "timeline", "html"), required=True)
    export.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the CLI; return 0 on success and 2 for invalid input or failed validation."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "live":
            if not 1 <= args.limit <= 100 or not 1 <= args.max_results <= 1000:
                raise ValueError("--limit must be 1..100 and --max-results must be 1..1000")
            if not 0 <= args.inspect_top <= args.max_results:
                raise ValueError("--inspect-top must be between 0 and --max-results")
            variants = []
            for raw in args.variant:
                language, separator, variant_text = raw.partition("=")
                if not separator or not language.strip() or not variant_text.strip():
                    raise ValueError("--variant must use LANG=TEXT")
                variants.append(LiveQueryVariant(text=variant_text.strip(), language=language.strip()))
            if args.multi_hop:
                report = LiveMultiHopResearchEngine().search(
                    args.question, variants=tuple(variants), max_hops=args.max_hops,
                    limit_per_provider=args.limit, max_candidates=args.max_results,
                )
            else:
                report = LiveHistoricalResearchEngine().search(
                    args.question, variants=tuple(variants),
                    limit_per_provider=args.limit, max_candidates=args.max_results,
                )
            lines = ["# Live research: " + report.question, ""]
            if args.multi_hop:
                lines.extend([
                    "Hops: " + str(report.hop_count) + " | hops with results: "
                    + ", ".join(str(value) for value in report.hops_with_results),
                    "",
                ])
                for hop in report.hops:
                    lines.extend(["## Hop " + str(hop.hop_index) + ": " + hop.query, "Candidates: " + str(len(hop.candidates)), ""])
            lines.extend([
                "Candidates: " + str(len(report.candidates))
                + " | provider failures: " + str(len(report.failures)),
                "",
            ])
            for index, candidate in enumerate(report.candidates, 1):
                record = candidate.record
                lines.extend([
                    "## " + str(index) + ". " + record.title,
                    "- Provider: " + record.provider,
                    "- URL: " + str(record.url),
                    "- Retrieval relevance (not truth): "
                    + format(candidate.relevance_score, ".3f"),
                    "- Matched terms: " + ", ".join(candidate.matched_terms),
                    "- Description: " + (record.description or "No description"),
                    "",
                ])
            if args.inspect_top:
                reader = SourceDocumentReader()
                inspected = set()
                for candidate in report.candidates:
                    url = candidate.record.url
                    if not url or url in inspected or len(inspected) >= args.inspect_top:
                        continue
                    inspected.add(url)
                    try:
                        document = reader.read(url)
                        hits = find_evidence_passages(document, candidate.query, limit=5)
                        lines.extend(["## Original source: " + (document.title or url), "- URL: " + url, "- Extracted passages: " + str(len(document.passages)), ""])
                        for hit in hits:
                            lines.append("- **" + hit.locator + "** (lexical match " + format(hit.relevance_score, ".2f") + "): " + hit.quote)
                        if not hits:
                            lines.append("- No lexical matches found in extracted text.")
                        lines.append("")
                    except (OSError, ValueError) as exc:
                        lines.extend(["## Source inspection failed: " + url, str(exc), ""])
            if report.failures:
                lines.extend(["## Provider failures", ""])
                lines.extend("- " + item.provider + " (" + item.query + "): " + item.error for item in report.failures)
                lines.append("")
            lines.extend(["## Limitations", ""])
            lines.extend("- " + warning for warning in report.warnings)
            _write_output("\n".join(lines), args.output)
            return 0
        dataset = load_dataset(args.dataset, validate=False)
        if args.command == "validate":
            dataset.require_valid()
            print("HistoryPy dataset is valid.")
            return 0
        if args.command == "audit":
            report = audit_citation_completeness(dataset)
            _write_output(json.dumps(asdict(report), indent=2, sort_keys=True), args.output)
            return 0
        if args.command == "dossier":
            dossier = build_historical_dossier(
                dataset,
                title=args.title,
                scope_note=args.scope_note,
                include_indeterminate_dates=not args.exclude_indeterminate_dates,
            )
            rendered = (
                json.dumps(asdict(dossier), ensure_ascii=False, indent=2, sort_keys=True)
                if args.format == "json"
                else render_historical_dossier(dossier)
            )
            _write_output(rendered, args.output)
            return 0
        if args.command == "learn":
            preferences = LearningPreferences(
                preferred_formats=tuple(args.section),
                language=args.language,
                allow_format_switching=not args.guided,
            )
            path = create_learning_path(
                dataset, args.event_id,
                preferences=preferences,
                study_minutes=args.study_minutes,
            )
            rendered = (
                json.dumps(path, ensure_ascii=False, indent=2)
                if args.format == "json"
                else render_learning_path_html(path)
            )
            _write_output(rendered, args.output)
            return 0
        if args.command == "research":
            variants = []
            for raw in args.variant:
                language, separator, text = raw.partition("=")
                if not separator or not language.strip() or not text.strip():
                    raise ValueError("--variant must use LANG=TEXT, for example bn=বাংলার ইতিহাস")
                variants.append(ResearchQueryVariant(text=text.strip(), language=language.strip()))
            semantic_index = embedder = None
            if args.semantic_model:
                semantic_index, embedder = build_multilingual_semantic_index(
                    dataset, model_name=args.semantic_model
                )
            report = HistoricalResearchWorkflow(
                dataset, semantic_index=semantic_index, embedder=embedder
            ).run(
                args.question,
                query_variants=tuple(variants),
                include_external=not args.no_external,
                verify_sources=not args.no_source_check,
                dossier_title=args.title,
                scope_note=args.scope_note,
            )
            rendered = (
                json.dumps(asdict(report), ensure_ascii=False, indent=2, sort_keys=True)
                if args.format == "json"
                else render_integrated_research_report(report)
            )
            _write_output(rendered, args.output)
            return 0
        if args.command == "evaluate":
            cases = json.loads(args.cases.read_text(encoding="utf-8"))
            if not isinstance(cases, list):
                raise ValueError("benchmark cases file must contain a JSON array")
            semantic_index = embedder = None
            if args.semantic_model:
                semantic_index, embedder = build_multilingual_semantic_index(
                    dataset, model_name=args.semantic_model
                )
            report = run_retrieval_benchmark(
                dataset,
                cases,
                cutoff=args.top_k,
                bootstrap_samples=args.bootstrap_samples,
                seed=args.seed,
                semantic_index=semantic_index,
                embedder=embedder,
            )
            _write_output(json.dumps(asdict(report), ensure_ascii=False, indent=2), args.output)
            return 0
        if args.format == "geojson":
            rendered = json.dumps(to_geojson(dataset), ensure_ascii=False, indent=2, sort_keys=True)
        elif args.format == "graphviz":
            rendered = to_graphviz_dot(dataset)
        elif args.format == "timeline":
            rendered = json.dumps(
                timeline_visualization_data(dataset),
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        else:
            rendered = render_visualization_html(dataset)
        _write_output(rendered, args.output)
        return 0
    except (OSError, TypeError, ValueError, KeyError) as exc:
        print(f"historypy: error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
