import pytest

from historypy.research.live_evidence_graph import LiveClaim, LiveEvidenceGraph
from historypy.research.source_documents import (
    DocumentPassage,
    EvidencePassage,
    SourceDocument,
)


def make_source(url="https://archive.example.org/record"):
    passage = DocumentPassage("The agreement was signed in the capital in 1952.", "page 2, block 1", 1)
    document = SourceDocument(url, url, "text/plain", "Archive record", None, "en", (passage,))
    hit = EvidencePassage(url, "Archive record", passage.locator, passage.text, 0.8, ("agreement",))
    return document, hit


def test_graph_requires_exact_source_quote_and_preserves_locator():
    graph = LiveEvidenceGraph()
    claim = graph.add_claim(LiveClaim.create(
        "The agreement was signed in the capital.", subject="agreement",
        predicate="signing_place", object="capital",
    ))
    document, passage = make_source()
    evidence = graph.add_evidence(document, passage, provider="archive-api")
    graph.link(claim.claim_id, evidence.evidence_id, "supports", reviewed=True, reviewer="historian")
    report = graph.report()
    assert report.evidence[0].locator == "page 2, block 1"
    assert report.claims[0].supporting_links[0].reviewer == "historian"
    assert report.claims[0].independent_support_groups == (evidence.source_group,)


def test_graph_rejects_quote_not_found_in_original_locator():
    graph = LiveEvidenceGraph()
    document, passage = make_source()
    wrong = EvidencePassage(passage.source_url, passage.title, passage.locator,
                            "This quote is not in the original document.", 1.0, ())
    with pytest.raises(ValueError, match="occur exactly"):
        graph.add_evidence(document, wrong)


def test_same_source_copies_do_not_inflate_independent_group_count():
    graph = LiveEvidenceGraph()
    claim = graph.add_claim(LiveClaim.create(
        "Treaty signed in 1952.", subject="treaty", predicate="year", object="1952",
    ))
    document, passage = make_source()
    first = graph.add_evidence(document, passage, provider="provider-a")
    second = graph.add_evidence(document, passage, provider="provider-b")
    graph.link(claim.claim_id, first.evidence_id, "supports", reviewed=True, reviewer="reviewer")
    report = graph.report()
    assert first.evidence_id == second.evidence_id
    assert report.evidence[0].providers == ("provider-a", "provider-b")
    assert len(report.claims[0].independent_support_groups) == 1


def test_explicit_dependency_group_clusters_distinct_reproductions():
    graph = LiveEvidenceGraph()
    claim = graph.add_claim(LiveClaim.create(
        "Agreement signed in capital.", subject="agreement", predicate="place", object="capital",
    ))
    doc1, hit1 = make_source("https://archive-a.example.org/copy")
    doc2, hit2 = make_source("https://archive-b.example.org/reproduction")
    e1 = graph.add_evidence(doc1, hit1, dependency_group="same-original-testimony")
    e2 = graph.add_evidence(doc2, hit2, dependency_group="same-original-testimony")
    graph.link(claim.claim_id, e1.evidence_id, "supports")
    graph.link(claim.claim_id, e2.evidence_id, "supports")
    assert len(graph.report().claims[0].independent_support_groups) == 1


def test_structured_disagreements_are_only_potential_conflicts():
    graph = LiveEvidenceGraph()
    first = graph.add_claim(LiveClaim.create(
        "Agreement signed in capital.", subject="agreement", predicate="place", object="capital",
    ))
    graph.add_claim(LiveClaim.create(
        "Agreement signed in port city.", subject="agreement", predicate="place", object="port city",
    ))
    second = graph._claims[next(key for key, value in graph._claims.items() if value.object == "port city")]
    report = graph.report()
    assert len(report.potential_conflicts) == 1
    assert set(report.potential_conflicts[0].claim_ids) == {first.claim_id, second.claim_id}
    assert report.potential_conflicts[0].status == "requires_human_review"


def test_reviewed_link_requires_reviewer_and_links_must_exist():
    graph = LiveEvidenceGraph()
    claim = graph.add_claim(LiveClaim.create(
        "A record exists.", subject="record", predicate="exists", object="yes",
    ))
    doc, hit = make_source()
    evidence = graph.add_evidence(doc, hit)
    with pytest.raises(ValueError, match="reviewer"):
        graph.link(claim.claim_id, evidence.evidence_id, "supports", reviewed=True)
    with pytest.raises(KeyError):
        graph.link("missing", evidence.evidence_id, "unclear")
