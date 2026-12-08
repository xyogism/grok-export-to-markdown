# grok-export-to-markdown

Convert a **Grok data export** into **one markdown file per conversation plus an index**, ready for agent memory, grep, or any search tool.

I keep my whole Grok history (well over a thousand conversations) as a read-only markdown library that my AI agents can search and cite. This is the generic, cleaned-up version of the converter that builds it.

*Built with Grok, for Grok users.*

## What you get

```
grok-markdown/
├── INDEX.md                 # every conversation, newest first: date, title, messages, link
├── index.json               # machine-readable: id, title, created/modified, file, counts, first message
└── conversations/
    ├── 2026-01-05_how-do-i-run-my-own-bitcoin-node_11111111.md
    └── ...
```

Each conversation file has a small metadata header (ID, created/modified, message counts, models, Grok's summary if any) followed by the messages in order:

```markdown
# How do I run my own Bitcoin node?

- **Conversation ID:** `11111111-...`
- **Created:** 2026-01-05 09:00 CST
...

## User — 2026-01-05 09:00 CST

How do I run my own Bitcoin node?

## Grok (grok-4) — 2026-01-05 09:00 CST

Install Bitcoin Core and let it sync.
```

## Use

1. Request your data export from Grok's settings and download it. Inside is `backend.json` (or `.json.gz`).
2. Run:

```sh
python3 -m grok_export_md backend.json.gz -o grok-markdown --tz America/Chicago
# or: pip install . && grok-export-to-markdown backend.json -o grok-markdown
```

Options: `--tz` (timestamps, default UTC), `--human-label` / `--assistant-label` (headings), `--max-assistant-chars N` (truncate very long replies).

## Details

- **Streams** the export with an incremental JSON reader, so multi-hundred-megabyte exports are fine. Reads `.gz` directly.
- **Branched conversations** (edits, regenerations): follows the conversation's leaf response back to the root, so you get the thread you actually kept; the number of omitted alternate responses is noted.
- Handles the timestamp formats seen in exports: ISO strings, epoch milliseconds, and `{"$date": {"$numberLong": ...}}`.
- Attachments are listed by ID only, never copied.
- Standard library only, Python 3.9+.

## Privacy

Your export contains everything you ever said to Grok. Keep the output on a machine you control. The `.gitignore` here blocks `backend*.json` so you don't commit it by accident. The test fixture is synthetic.

## Tests

```sh
python3 -m unittest discover -s tests
```

## License

MIT
