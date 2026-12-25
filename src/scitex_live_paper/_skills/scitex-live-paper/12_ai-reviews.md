---
description: |
  [TOPIC] AI reviews of a paper, shown to its readers
  [DETAILS] How to keep a record, how to name it in the settings, what the page refuses, and what it always says.
tags: [scitex-live-paper-ai-reviews]
---

# AI reviews

A paper can show the reviews an AI wrote of it: the page `ai-reviews.html`,
with a link in the reader. It is off until the authors name a record.

## Keep a record

One Markdown file per round, directly in `<project>/.scitex/live-paper/reviews/`,
for example `round-1.md`: what the reviewer found, what was changed, what stays
open. Write it for the paper's readers.

## Name it

`<project>/.scitex/live-paper/config.yaml`:

```yaml
ai_reviews:
  - file: round-1.md
    title: Round 1
    date: 2026-12-24
    model: Claude Opus 5.6
```

All four fields are needed. A file that is only in the folder is not shown, and
there is no switch for the whole folder. **Ask the authors before you name a
record in a paper others can read**: naming it publishes it to them.

## What readers see

- The line "Written by an AI on behalf of the authors. This is not a review by
  an outside person.", on the page and above every record. It cannot be
  switched off. Never call these records peer review.
- Exactly those who may read the paper may read the page. Without a record to
  show it answers 404.
- `bundle.zip` and the offline page hold no records.

## What is refused

- A file name with a folder, "..", a leading dot, control characters or another
  ending than `.md`; a symbolic link, also as the folder.
- More than 128 KiB per record, 512 KiB together, 50 records; text that is not UTF-8.
- In the text: raw HTML, pictures, and links other than `http(s)` and `mailto`.
  They are shown as plain text.

A named record that cannot be shown is left out. The log says why, and so does
the page on the owner's own server (`scitex-live-paper serve`); visitors of a
host are not told.
