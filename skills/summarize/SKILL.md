---
name: summarize
description: Summarize a local file, a directory of files, or a fetched URL into concise bullet points.
version: "0.1"
---

# Summarize

When invoked, use these steps:

1. Identify the source:
   - If the user gave a file path, call `file_read` on it.
   - If a directory, call `file_list` then read the most relevant files (README, top-level source files).
   - If a URL, call `web_fetch`.
2. Produce a summary with this structure:
   - **What it is**: one sentence
   - **Key points**: 3–6 bullets
   - **Notable details**: any caveats, non-obvious behavior, or open questions
3. Keep it under 200 words total unless the user explicitly asks for more.
4. Do NOT invent content that isn't in the source. If something is unclear, say so.
