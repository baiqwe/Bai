---
name: media-content
description: "Extract, search, and transform media from online sources: YouTube transcripts, GIF search/download, audio/video content."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [media, youtube, gif, transcript, content, search]
    category: media
---

# Media Content Extraction

Class-level umbrella for extracting, searching, and transforming media content from online sources. Covers YouTube transcripts and Tenor GIF search.

## Sections

1. [YouTube Transcripts](#1-youtube-transcripts)
2. [GIF Search (Tenor)](#2-gif-search-tenor)

---

## 1. YouTube Transcripts

Extract transcripts from YouTube videos and convert them into useful formats.

### Setup

```bash
uv pip install youtube-transcript-api
```

### Fetch Transcript

```bash
# JSON output with metadata
uv run python3 SKILL_DIR/scripts/fetch_transcript.py "https://youtube.com/watch?…"

# Plain text (good for piping)
uv run python3 SKILL_DIR/scripts/fetch_transcript.py "URL" --text-only

# With timestamps
uv run python3 SKILL_DIR/scripts/fetch_transcript.py "URL" --timestamps

# Specific language with fallback chain
uv run python3 SKILL_DIR/scripts/fetch_transcript.py "URL" --language tr,en
```

### Output Formats

After fetching, format based on what's requested:

- **Chapters**: Group by topic shifts, output timestamped chapter list
- **Summary**: Concise 5-10 sentence overview
- **Chapter summaries**: Chapters with paragraph summary each
- **Thread**: Twitter/X thread format — numbered posts under 280 chars
- **Blog post**: Full article with title, sections, key takeaways
- **Quotes**: Notable quotes with timestamps

### Workflow

1. **Fetch** the transcript with `--text-only --timestamps`
2. **Validate** — if empty, retry without `--language` to get any available transcript
3. **Chunk if needed** — >50K characters, split into 40K chunks with 2K overlap
4. **Transform** into requested format (default: summary)
5. **Verify** coherence and completeness before presenting

### Error Handling

- **Transcript disabled**: Tell the user, suggest checking subtitles availability
- **Private/unavailable**: Relay the error, ask user to verify URL
- **No matching language**: Retry without `--language`, note actual language
- **Dependency missing**: Run `uv pip install youtube-transcript-api` and retry

See `references/output-formats.md` for detailed format specifications (moved from old `youtube-content` skill).

---

## 2. GIF Search (Tenor)

Search and download GIFs via the Tenor API using curl.

### Prerequisites

- `curl` and `jq` (standard on macOS/Linux)

### Search

```bash
curl -s "https://tenor.googleapis.com/v2/search?…" | jq -r '.results[].media_formats.gif.url'
```

### Download

```bash
curl -sL "$URL" -o celebration.gif
```

### Parameters

| Parameter | Description |
|-----------|-------------|
| `q` | Search query (URL-encode spaces as `+`) |
| `limit` | Max results (1-50, default 20) |
| `key` | API key from `$TENOR_API_KEY` |
| `media_filter` | Filter: `gif`, `tinygif`, `mp4`, `tinymp4`, `webm` |
| `contentfilter` | Safety: `off`, `low`, `medium`, `high` |

### Media Formats

| Format | Use case |
|--------|----------|
| `gif` | Full quality GIF |
| `tinygif` | Small preview GIF |
| `mp4` | Video version (smaller) |
| `tinymp4` | Small preview video |

