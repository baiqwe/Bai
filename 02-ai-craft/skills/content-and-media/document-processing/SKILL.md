---
name: document-processing
description: Extract text from PDFs/scans (pymupdf, marker-pdf, web_extract) and edit PDF text via nano-pdf CLI.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [pdf, documents, ocr, extraction, text, editing, scanning]
    related_skills: [powerpoint, arxiv]
---

# Document Processing — PDF Extraction & Editing

Extract text from PDFs (text-based, scanned, and remote) using multiple tools, and edit PDF text with natural-language commands.

## When to Use

- User shares a PDF and wants its text extracted or analyzed
- User uploaded a scanned document (image-based PDF)
- User wants to fix a typo or update text in a PDF
- User wants batch processing of multiple documents
- User needs OCR for scanned/photographed documents

## Subsections

### 1. PDF & Document Extraction

Load `references/ocr-and-documents.md` for the full guide. Decision tree:

1. **Remote URL?** Always try `web_extract(urls=[...])` first — handles PDF-to-markdown with no local deps.
2. **Text-based PDF?** Use **pymupdf** (lightweight, instant, ~25MB install).
3. **Scanned/OCR needed?** Use **marker-pdf** (~3-5GB with PyTorch, OCR support, 90+ languages, equations, complex layouts).
4. **Split/merge/search?** pymupdf handles all three natively — no extra dependencies.

### 2. PDF Text Editing

Load `references/nano-pdf.md` for:
- Fixing typos: `nano-pdf edit report.pdf 3 "Change January to February"`
- Changing titles, names, dates via natural language
- Page numbering is version-dependent (0-based or 1-based)
- Requires API key for LLM backend

## Quick Reference

| Task | Tool | Install Size |
|------|------|-------------|
| Extract text from text-PDF | pymupdf | ~25MB |
| OCR scanned PDF | marker-pdf | ~3-5GB |
| Remote PDF extraction | web_extract | Zero |
| Edit PDF text | nano-pdf | pip package |
| Split/merge PDFs | pymupdf | ~25MB |

## Pitfalls

- **web_extract** is always first choice for URLs — no local install needed
- **marker-pdf** downloads ~2.5GB of models to `~/.cache/huggingface/` on first use; warn the user about disk space
- **nano-pdf** page numbering may be 0-based or 1-based depending on version — verify by checking output
- For DOCX files, use `python-docx` (far better than OCR)

