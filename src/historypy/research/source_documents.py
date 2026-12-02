"""Fetch and inspect public historical source documents with stable locators.

This module deliberately extracts source text; it does not decide whether a claim
is true. Search matches are passages for human/researcher review, not conclusions.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import ClassVar
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


@dataclass(frozen=True, slots=True)
class DocumentPassage:
    text: str
    locator: str
    ordinal: int


@dataclass(frozen=True, slots=True)
class SourceDocument:
    url: str
    final_url: str
    content_type: str
    title: str | None
    author: str | None
    language: str | None
    passages: tuple[DocumentPassage, ...]
    metadata: tuple[tuple[str, str], ...] = ()

    @property
    def text(self) -> str:
        return "\n\n".join(item.text for item in self.passages)


@dataclass(frozen=True, slots=True)
class EvidencePassage:
    source_url: str
    title: str | None
    locator: str
    quote: str
    relevance_score: float
    matched_terms: tuple[str, ...]


class SourceDocumentError(ValueError):
    """Raised when a source cannot be safely or meaningfully inspected."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _HTMLTextParser(HTMLParser):
    BLOCKS: ClassVar[frozenset[str]] = frozenset({"p", "blockquote", "li", "h1", "h2", "h3", "h4", "h5", "h6"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.author: str | None = None
        self.language: str | None = None
        self._in_title = False
        self._skip_depth = 0
        self._stack: list[str] = []
        self._current: list[str] = []
        self._passages: list[DocumentPassage] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attrs_dict = dict(attrs)
        if tag in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = True
        if tag == "html":
            self.language = attrs_dict.get("lang")
        if tag == "meta":
            key = (attrs_dict.get("name") or attrs_dict.get("property") or "").casefold()
            if key in {"author", "article:author"}:
                self.author = attrs_dict.get("content")
        if tag in self.BLOCKS:
            if self._current:
                self._flush()
            self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript", "svg"} and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCKS and tag in self._stack:
            self._flush()
            self._stack.remove(tag)

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        cleaned = " ".join(data.split())
        if not cleaned:
            return
        if self._in_title:
            self.title_parts.append(cleaned)
        if self._stack:
            self._current.append(cleaned)

    def _flush(self) -> None:
        text = " ".join(self._current).strip()
        self._current.clear()
        if len(text) >= 20:
            ordinal = len(self._passages) + 1
            self._passages.append(DocumentPassage(text, f"paragraph {ordinal}", ordinal))


def _validate_public_url(url: str, resolver: Callable = socket.getaddrinfo) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"}:
        raise SourceDocumentError("Only HTTP and HTTPS source URLs are supported.")
    if not parsed.hostname or parsed.username or parsed.password:
        raise SourceDocumentError("The source URL must have a public hostname and no credentials.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise SourceDocumentError("The source URL contains an invalid port.") from exc
    if port is not None and not 1 <= port <= 65535:
        raise SourceDocumentError("The source URL contains an invalid port.")
    try:
        addresses = resolver(parsed.hostname, port or (443 if parsed.scheme == "https" else 80))
    except OSError as exc:
        raise SourceDocumentError(f"Could not resolve source host: {exc}") from exc
    if not addresses:
        raise SourceDocumentError("The source hostname did not resolve.")
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0].split("%", 1)[0])
        if not ip.is_global:
            raise SourceDocumentError("Private, local, and non-public source addresses are blocked.")


class SourceDocumentReader:
    """Read public HTML, plain text, or PDF documents with bounded network access.

    Redirects are rejected rather than followed blindly. PDF support is optional:
    install PyMuPDF to enable it. OCR is intentionally not run automatically.
    """

    def __init__(
        self,
        *,
        timeout: float = 15.0,
        max_bytes: int = 12_000_000,
        max_pages: int = 500,
        user_agent: str = "HistoryPy/1.1 (+https://github.com/rn577534-beep/HistoryPy)",
        opener=None,
        resolver: Callable = socket.getaddrinfo,
    ) -> None:
        if timeout <= 0 or max_bytes < 1 or max_pages < 1:
            raise ValueError("timeout, max_bytes, and max_pages must be positive")
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.max_pages = max_pages
        self.user_agent = user_agent
        self._opener = opener or build_opener(_NoRedirect())
        self._resolver = resolver

    def read(self, url: str) -> SourceDocument:
        _validate_public_url(url, self._resolver)
        request = Request(url, headers={"User-Agent": self.user_agent, "Accept": "text/html, text/plain, application/pdf"})
        try:
            response = self._opener.open(request, timeout=self.timeout)
        except HTTPError as exc:
            if 300 <= exc.code < 400:
                raise SourceDocumentError("Redirect received; inspect and submit the new public URL explicitly.") from exc
            raise SourceDocumentError(f"Source server returned HTTP {exc.code}.") from exc
        except (URLError, TimeoutError, OSError) as exc:
            raise SourceDocumentError(f"Source request failed: {exc}") from exc
        with response:
            final_url = response.geturl()
            _validate_public_url(final_url, self._resolver)
            if final_url != url:
                raise SourceDocumentError("The response URL changed; redirected sources are not followed automatically.")
            content_type = response.headers.get_content_type().casefold()
            if content_type not in {"text/html", "text/plain", "application/pdf", "application/xhtml+xml"}:
                raise SourceDocumentError(f"Unsupported content type: {content_type}")
            declared_length = response.headers.get("Content-Length")
            if declared_length and int(declared_length) > self.max_bytes:
                raise SourceDocumentError("Source exceeds the configured download size limit.")
            body = response.read(self.max_bytes + 1)
            if len(body) > self.max_bytes:
                raise SourceDocumentError("Source exceeds the configured download size limit.")
            charset = response.headers.get_content_charset() or "utf-8"

        if content_type == "application/pdf" or body.startswith(b"%PDF-"):
            return self._read_pdf(url, final_url, body)
        try:
            decoded = body.decode(charset, errors="replace")
        except LookupError:
            decoded = body.decode("utf-8", errors="replace")
        if content_type in {"text/html", "application/xhtml+xml"}:
            parser = _HTMLTextParser()
            parser.feed(decoded)
            parser.close()
            return SourceDocument(
                url, final_url, content_type,
                " ".join(parser.title_parts) or None, parser.author, parser.language,
                tuple(parser._passages),
            )
        passages = tuple(
            DocumentPassage(part.strip(), f"paragraph {index}", index)
            for index, part in enumerate(re.split(r"\n\s*\n", decoded), 1)
            if len(part.strip()) >= 20
        )
        return SourceDocument(url, final_url, content_type, None, None, None, passages)

    def _read_pdf(self, url: str, final_url: str, body: bytes) -> SourceDocument:
        try:
            import pymupdf
        except ImportError as exc:
            raise SourceDocumentError(
                "PDF extraction requires the optional 'pymupdf' package. Install it with: pip install pymupdf"
            ) from exc
        try:
            document = pymupdf.open(stream=body, filetype="pdf")
            if document.page_count > self.max_pages:
                raise SourceDocumentError("PDF exceeds the configured page limit.")
            passages: list[DocumentPassage] = []
            for page_number, page in enumerate(document, 1):
                blocks = page.get_text("blocks", sort=True)
                for block in blocks:
                    text = str(block[4]).strip()
                    if len(text) >= 20:
                        ordinal = len(passages) + 1
                        passages.append(DocumentPassage(text, f"page {page_number}, block {block[5] + 1}", ordinal))
            metadata = document.metadata or {}
            title = metadata.get("title") or None
            author = metadata.get("author") or None
            document.close()
        except SourceDocumentError:
            raise
        except Exception as exc:
            raise SourceDocumentError(f"Could not parse PDF: {exc}") from exc
        return SourceDocument(url, final_url, "application/pdf", title, author, None, tuple(passages))


def find_evidence_passages(
    document: SourceDocument,
    question: str,
    *,
    limit: int = 10,
    min_score: float = 0.0,
) -> tuple[EvidencePassage, ...]:
    """Rank exact source passages by lexical overlap; never convert them into claims."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question cannot be empty")
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    if not 0 <= min_score <= 1:
        raise ValueError("min_score must be between 0 and 1")
    stopwords = {
        "a", "an", "the", "was", "were", "is", "are", "be", "been", "being",
        "of", "in", "on", "at", "to", "for", "from", "by", "and", "or", "with",
        "what", "where", "when", "who", "why", "how", "which", "did", "does",
        "do", "after", "before", "during", "that", "this",
    }
    tokens = tuple(dict.fromkeys(
        token.casefold() for token in re.findall(r"[^\W_]+", question, flags=re.UNICODE)
        if len(token) > 1 and token.casefold() not in stopwords
    ))
    if not tokens:
        return ()
    matches: list[EvidencePassage] = []
    for passage in document.passages:
        passage_tokens = set(
            token.casefold() for token in re.findall(r"[^\W_]+", passage.text, flags=re.UNICODE)
        )
        found = tuple(token for token in tokens if token in passage_tokens)
        score = round(len(found) / len(tokens), 4)
        if found and score >= min_score:
            matches.append(EvidencePassage(
                document.url, document.title, passage.locator, passage.text, score, found
            ))
    return tuple(sorted(matches, key=lambda item: (-item.relevance_score, item.locator))[:limit])


__all__ = [
    "DocumentPassage", "EvidencePassage", "SourceDocument", "SourceDocumentError",
    "SourceDocumentReader", "find_evidence_passages",
]
