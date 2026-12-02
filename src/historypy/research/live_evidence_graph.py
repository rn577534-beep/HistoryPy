"""Structured live claim/evidence graph with explicit human assessments.

This graph records claims and source passages. It never infers that a passage
supports or refutes a claim, nor does it turn source counts into truth scores.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import re
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

from historypy.research.source_documents import EvidencePassage, SourceDocument


EvidenceAssessment = Literal["supports", "challenges", "context", "unclear"]


def _required(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} cannot be empty")
    return value.strip()


def _canonical_source_url(url: str) -> str:
    parsed = urlsplit(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("evidence source must use an absolute HTTP(S) URL")
    return urlunsplit((parsed.scheme.casefold(), parsed.netloc.casefold(),
                       parsed.path.rstrip("/") or "/", "", ""))


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class LiveClaim:
    claim_id: str
    text: str
    subject: str
    predicate: str
    object: str

    @classmethod
    def create(cls, text: str, *, subject: str, predicate: str, object: str) -> "LiveClaim":
        clean_text = _required(text, "claim text")
        clean_subject = _required(subject, "subject")
        clean_predicate = _required(predicate, "predicate")
        clean_object = _required(object, "object")
        claim_id = "claim-" + _digest(clean_subject.casefold(), clean_predicate.casefold(),
                                      clean_object.casefold(), clean_text.casefold())[:20]
        return cls(claim_id, clean_text, clean_subject, clean_predicate, clean_object)


@dataclass(frozen=True, slots=True)
class LiveEvidence:
    evidence_id: str
    source_url: str
    title: str | None
    locator: str
    quote: str
    source_group: str
    providers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LiveEvidenceLink:
    claim_id: str
    evidence_id: str
    assessment: EvidenceAssessment
    reviewed: bool = False
    reviewer: str | None = None

    def __post_init__(self) -> None:
        if self.assessment not in {"supports", "challenges", "context", "unclear"}:
            raise ValueError("unsupported evidence assessment")
        if self.reviewed and not (self.reviewer and self.reviewer.strip()):
            raise ValueError("reviewer is required for a reviewed evidence link")


@dataclass(frozen=True, slots=True)
class ClaimEvidenceSummary:
    claim: LiveClaim
    supporting_links: tuple[LiveEvidenceLink, ...]
    challenging_links: tuple[LiveEvidenceLink, ...]
    contextual_links: tuple[LiveEvidenceLink, ...]
    unclear_links: tuple[LiveEvidenceLink, ...]
    independent_support_groups: tuple[str, ...]
    independent_challenge_groups: tuple[str, ...]
    warning: str


@dataclass(frozen=True, slots=True)
class PotentialConflict:
    claim_ids: tuple[str, str]
    subject: str
    predicate: str
    values: tuple[str, str]
    status: str = "requires_human_review"


@dataclass(frozen=True, slots=True)
class LiveEvidenceGraphReport:
    claims: tuple[ClaimEvidenceSummary, ...]
    evidence: tuple[LiveEvidence, ...]
    links: tuple[LiveEvidenceLink, ...]
    potential_conflicts: tuple[PotentialConflict, ...]
    warnings: tuple[str, ...]


class LiveEvidenceGraph:
    """Build an evidence graph only from supplied claims and extracted passages."""

    def __init__(self) -> None:
        self._claims: dict[str, LiveClaim] = {}
        self._evidence: dict[str, LiveEvidence] = {}
        self._links: dict[tuple[str, str], LiveEvidenceLink] = {}

    def add_claim(self, claim: LiveClaim) -> LiveClaim:
        if not isinstance(claim, LiveClaim):
            raise TypeError("claim must be a LiveClaim")
        existing = self._claims.get(claim.claim_id)
        if existing is not None and existing != claim:
            raise ValueError("claim ID collision with different claim content")
        self._claims[claim.claim_id] = claim
        return claim

    def add_evidence(
        self,
        document: SourceDocument,
        passage: EvidencePassage,
        *,
        provider: str | None = None,
        dependency_group: str | None = None,
    ) -> LiveEvidence:
        if not isinstance(document, SourceDocument) or not isinstance(passage, EvidencePassage):
            raise TypeError("document and passage must be source document/evidence passage values")
        source_url = _canonical_source_url(document.url)
        if _canonical_source_url(passage.source_url) != source_url:
            raise ValueError("evidence passage URL does not match its source document")
        source_passages = {item.locator: item.text for item in document.passages}
        original = source_passages.get(passage.locator)
        if original is None or not passage.quote or passage.quote not in original:
            raise ValueError("evidence quote must occur exactly in the located source passage")
        explicit_group = _required(dependency_group, "dependency_group") if dependency_group else None
        source_group = "group-" + _digest(explicit_group)[:20] if explicit_group else "url-" + _digest(source_url)[:20]
        evidence_id = "evidence-" + _digest(source_url, passage.locator, passage.quote)[:20]
        providers = (provider.strip(),) if provider and provider.strip() else ()
        record = LiveEvidence(evidence_id, source_url, passage.title or document.title,
                              passage.locator, passage.quote, source_group, providers)
        previous = self._evidence.get(evidence_id)
        if previous is not None:
            if previous.source_group != source_group:
                raise ValueError("same evidence cannot be assigned conflicting source groups")
            record = replace(previous, providers=tuple(sorted(set(previous.providers + providers))))
        self._evidence[evidence_id] = record
        return record

    def link(
        self,
        claim_id: str,
        evidence_id: str,
        assessment: EvidenceAssessment,
        *,
        reviewed: bool = False,
        reviewer: str | None = None,
    ) -> LiveEvidenceLink:
        if claim_id not in self._claims:
            raise KeyError(f"unknown claim: {claim_id}")
        if evidence_id not in self._evidence:
            raise KeyError(f"unknown evidence: {evidence_id}")
        link = LiveEvidenceLink(claim_id, evidence_id, assessment, reviewed, reviewer)
        key = (claim_id, evidence_id)
        previous = self._links.get(key)
        if previous is not None and previous != link:
            raise ValueError("claim/evidence link already exists with a different assessment")
        self._links[key] = link
        return link

    def report(self) -> LiveEvidenceGraphReport:
        summaries: list[ClaimEvidenceSummary] = []
        for claim in sorted(self._claims.values(), key=lambda item: item.claim_id):
            links = tuple(link for link in self._links.values() if link.claim_id == claim.claim_id)
            by_assessment = {
                name: tuple(link for link in links if link.assessment == name)
                for name in ("supports", "challenges", "context", "unclear")
            }
            support_groups = tuple(sorted({
                self._evidence[link.evidence_id].source_group
                for link in by_assessment["supports"]
            }))
            challenge_groups = tuple(sorted({
                self._evidence[link.evidence_id].source_group
                for link in by_assessment["challenges"]
            }))
            summaries.append(ClaimEvidenceSummary(
                claim, by_assessment["supports"], by_assessment["challenges"],
                by_assessment["context"], by_assessment["unclear"],
                support_groups, challenge_groups,
                "Assessments are explicit reviewer labels; source-group counts are not truth or confidence scores.",
            ))

        conflicts: list[PotentialConflict] = []
        claims = tuple(self._claims.values())
        for index, left in enumerate(claims):
            for right in claims[index + 1:]:
                same_subject = left.subject.casefold() == right.subject.casefold()
                same_predicate = left.predicate.casefold() == right.predicate.casefold()
                different_values = left.object.casefold() != right.object.casefold()
                if same_subject and same_predicate and different_values:
                    ordered_pair = tuple(sorted((left, right), key=lambda item: item.claim_id))
                    conflicts.append(PotentialConflict(
                        (ordered_pair[0].claim_id, ordered_pair[1].claim_id),
                        left.subject, left.predicate,
                        (ordered_pair[0].object, ordered_pair[1].object),
                    ))
        return LiveEvidenceGraphReport(
            tuple(summaries),
            tuple(sorted(self._evidence.values(), key=lambda item: item.evidence_id)),
            tuple(sorted(self._links.values(), key=lambda item: (item.claim_id, item.evidence_id))),
            tuple(sorted(conflicts, key=lambda item: item.claim_ids)),
            (
                "Claims must be supplied by a researcher or a separately configured extraction model.",
                "Evidence assessments are never inferred from lexical overlap; a reviewer must assign supports/challenges/context/unclear.",
                "Different URLs may reproduce the same underlying source. Supply a shared dependency_group when that relationship is known.",
                "Potential conflicts are structured value disagreements only; they require human review and are not adjudicated contradictions.",
                "Independent source-group counts are descriptive, not historical confidence or proof.",
            ),
        )


__all__ = [
    "ClaimEvidenceSummary", "EvidenceAssessment", "LiveClaim", "LiveEvidence",
    "LiveEvidenceGraph", "LiveEvidenceGraphReport", "LiveEvidenceLink", "PotentialConflict",
]
