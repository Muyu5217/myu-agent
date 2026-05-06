---
name: code-review
description: Review a code file or diff for correctness, readability, and common pitfalls. Outputs a prioritized list.
version: "0.1"
---

# Code Review

Workflow:

1. Obtain the code:
   - File path → `file_read`
   - Git diff → `terminal` with `git diff <ref>`
2. Review focus areas (in this order):
   - **Correctness**: logic bugs, edge cases, off-by-one errors, unhandled failures.
   - **Safety**: injection, unvalidated input, resource leaks, concurrency hazards.
   - **Readability**: unclear naming, dead code, duplicated blocks.
   - **Performance**: only flag real concerns (N+1, O(n²) on user input, etc.).
3. Output format:
   ```
   ## Must fix
   - <file:line> short description
   ## Should fix
   - ...
   ## Nice to have
   - ...
   ```
4. Be specific: always cite `path:line` when referencing code.
5. Skip stylistic nits a linter would catch.
