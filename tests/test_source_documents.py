from email.message import Message
from io import BytesIO

import pytest

from historypy.research.source_documents import (
    SourceDocumentError,
    SourceDocumentReader,
    find_evidence_passages,
)


class FakeResponse(BytesIO):
    def __init__(self, body, content_type="text/html", url="https://example.org/doc"):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = content_type
        self.url = url

    def geturl(self):
        return self.url


class FakeOpener:
    def __init__(self, response):
        self.response = response
        self.request = None

    def open(self, request, timeout):
        self.request = request
        return self.response


def public_resolver(host, port):
    return [(None, None, None, None, ("93.184.216.34", port))]


def test_reads_html_with_title_author_and_paragraph_locators():
    body = b"""<html lang="en"><head><title>Archive Record</title>
    <meta name="author" content="Historical Archive"></head><body>
    <h1>Primary record</h1><p>The treaty was signed in the capital after negotiations.</p>
    <script>ignore this tracking text</script></body></html>"""
    opener = FakeOpener(FakeResponse(body))
    reader = SourceDocumentReader(opener=opener, resolver=public_resolver)
    doc = reader.read("https://example.org/doc")
    assert doc.title == "Archive Record"
    assert doc.author == "Historical Archive"
    assert doc.language == "en"
    assert doc.passages[0].locator == "paragraph 1"
    assert "tracking" not in doc.text


def test_evidence_passages_are_exact_quotes_not_generated_claims():
    body = b"<p>The treaty was signed in the capital after negotiations.</p>"
    doc = SourceDocumentReader(
        opener=FakeOpener(FakeResponse(body)), resolver=public_resolver
    ).read("https://example.org/doc")
    hits = find_evidence_passages(doc, "Where was treaty signed?")
    assert len(hits) == 1
    assert hits[0].quote == "The treaty was signed in the capital after negotiations."
    assert hits[0].locator == "paragraph 1"
    assert hits[0].matched_terms == ("treaty", "signed")


def test_blocks_private_hosts_and_non_http_schemes():
    def private_resolver(host, port):
        return [(None, None, None, None, ("127.0.0.1", port))]
    reader = SourceDocumentReader(resolver=private_resolver)
    with pytest.raises(SourceDocumentError, match="Private"):
        reader.read("http://localhost/private")
    with pytest.raises(SourceDocumentError, match="HTTP"):
        reader.read("file:///etc/passwd")


def test_rejects_unsupported_content_type_and_oversize_body():
    opener = FakeOpener(FakeResponse(b"binary", "application/octet-stream"))
    reader = SourceDocumentReader(opener=opener, resolver=public_resolver)
    with pytest.raises(SourceDocumentError, match="Unsupported"):
        reader.read("https://example.org/doc")

    opener = FakeOpener(FakeResponse(b"x" * 30, "text/plain"))
    reader = SourceDocumentReader(opener=opener, resolver=public_resolver, max_bytes=10)
    with pytest.raises(SourceDocumentError, match="size limit"):
        reader.read("https://example.org/doc")


def test_rejects_redirects_without_following_them():
    from urllib.error import HTTPError
    class RedirectOpener:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 302, "redirect", {}, None)
    reader = SourceDocumentReader(opener=RedirectOpener(), resolver=public_resolver)
    with pytest.raises(SourceDocumentError, match="Redirect"):
        reader.read("https://example.org/doc")


def test_evidence_search_validates_question_and_limits():
    from historypy.research.source_documents import SourceDocument, DocumentPassage
    doc = SourceDocument("https://example.org/doc", "https://example.org/doc",
                         "text/plain", None, None, None,
                         (DocumentPassage("A historical treaty record with a date.", "paragraph 1", 1),))
    with pytest.raises(ValueError):
        find_evidence_passages(doc, "")
    with pytest.raises(ValueError):
        find_evidence_passages(doc, "treaty", limit=0)
