# Live source document and evidence layer

The live discovery engine finds candidate records. This layer reads a researcher-selected
public source URL and preserves document locators so a reviewer can inspect the original.

## Supported formats

- HTML/XHTML: title, author metadata, language, headings, paragraphs and list items.
- Plain text: blank-line-separated passages.
- PDF: page/block passages when the optional `pymupdf` dependency is installed.

PDF text extraction does not OCR scanned pages. Reading order and extraction quality depend
on the source PDF's text layer. Always inspect the original page where layout matters.

## Safety and network limits

Only public HTTP/HTTPS hosts are accepted. Local/private IP destinations are blocked;
redirects are rejected and must be reviewed and submitted as a new URL. Requests have a
timeout and byte limit. Unsupported MIME types and oversized files are rejected. This
is a conservative client-side SSRF safeguard, not a substitute for a hardened network
sandbox or an institutional source-access policy.

## Evidence matching

`find_evidence_passages(document, question)` ranks exact passages by lexical overlap.
It returns the source's original passage text and a paragraph or page/block locator.
It does not infer a proposition, determine truth, assess source independence, or
generate a historical narrative. A lexical score is not confidence.

## Example

```python
from historypy import SourceDocumentReader, find_evidence_passages

document = SourceDocumentReader().read("https://example.org/public-record.html")
for passage in find_evidence_passages(document, "treaty negotiations", limit=5):
    print(passage.locator, passage.relevance_score, passage.quote)
```

Install PDF support separately with `pip install pymupdf`. OCR is not automatic.
