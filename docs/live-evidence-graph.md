# Live claim/evidence graph

The live source reader preserves source passages. This graph adds a structured layer for
researchers to enter propositions and explicitly assess which passages support, challenge,
contextualize, or do not resolve a proposition.

## Important design boundary

HistoryPy does **not** infer support/refutation from keyword overlap. A reviewer must assign
the relationship. The graph preserves the reviewer label and reviewer identity. An optional
claim-extraction model may be integrated separately later, but its outputs must remain
unreviewed until checked against the cited passage.

## Source independence

Evidence records are deduplicated by canonical source URL, passage locator, and exact quote.
Provider names are metadata, not independent corroboration. When two URLs are known copies
of one underlying document or testimony, pass the same explicit `dependency_group`.
HistoryPy does not guess source dependence from website names.

## Conflict candidates

When two structured claims have the same subject and predicate but different object values,
the graph emits a `requires_human_review` candidate. This is not an adjudicated contradiction:
the values may refer to different dates, definitions, contexts, or levels of precision.

## Example

```python
from historypy import LiveClaim, LiveEvidenceGraph, SourceDocumentReader, find_evidence_passages

document = SourceDocumentReader().read("https://example.org/public-record.html")
passage = find_evidence_passages(document, "treaty signing location")[0]

graph = LiveEvidenceGraph()
claim = graph.add_claim(LiveClaim.create(
    "The treaty was signed in the capital.",
    subject="treaty", predicate="signing_place", object="capital",
))
evidence = graph.add_evidence(document, passage, provider="archive")
graph.link(claim.claim_id, evidence.evidence_id, "supports",
           reviewed=True, reviewer="researcher")
report = graph.report()
```

The report intentionally has no truth score or automatic confidence percentage.
