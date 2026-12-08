#!/usr/bin/env python3
"""grok-export-to-markdown: turn a Grok data export into one markdown file per conversation + an index.

Input: the `backend.json` (or `backend.json.gz`) from a Grok account data export. Its shape is
    {"conversations": [{"conversation": {...}, "responses": [{"response": {...}}, ...]}, ...], ...}
Python 3.9+, standard library only. Streams the file, so it works on very large exports.
"""
from __future__ import annotations

import argparse
import collections
import datetime
import gzip
import json
import os
import re
import sys

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

UTC = datetime.timezone.utc
_MIN = datetime.datetime.min.replace(tzinfo=UTC)


# ------------------------------------------------------------------ streaming JSON reader
def stream_export(path):
    """Yield ('conversation', obj) for each element of the top-level "conversations" array and
    ('key', name, value) for every other top-level key. Reads the file in chunks."""
    f = gzip.open(path, "rt", encoding="utf-8") if str(path).endswith(".gz") else open(path, "r", encoding="utf-8")
    dec = json.JSONDecoder()
    st = {"buf": f.read(1 << 20), "pos": 0}

    def fill():
        more = f.read(1 << 22)
        st["buf"] = st["buf"][st["pos"]:] + more
        st["pos"] = 0
        return bool(more)

    def ws():
        while True:
            b, p = st["buf"], st["pos"]
            while p < len(b) and b[p] in " \t\r\n":
                p += 1
            st["pos"] = p
            if p < len(b) or not fill():
                return

    def peek():
        ws()
        return st["buf"][st["pos"]] if st["pos"] < len(st["buf"]) else ""

    def decode():
        while True:
            try:
                o, e = dec.raw_decode(st["buf"], st["pos"])
                st["pos"] = e
                return o
            except json.JSONDecodeError:
                if not fill():
                    raise

    def expect(ch):
        if peek() != ch:
            raise ValueError(f"unexpected JSON near byte {st['pos']}: expected {ch!r}, got {peek()!r}")
        st["pos"] += 1

    expect("{")
    while True:
        if peek() == "}":
            break
        if peek() == ",":
            st["pos"] += 1
            ws()
            if peek() == "}":
                break
        key = decode()
        expect(":")
        ws()
        if key == "conversations":
            expect("[")
            while True:
                c = peek()
                if c == "]":
                    st["pos"] += 1
                    break
                if c == ",":
                    st["pos"] += 1
                    ws()
                    continue
                yield ("conversation", decode())
        else:
            yield ("key", key, decode())
    f.close()


# ------------------------------------------------------------------ helpers
def parse_time(v):
    """Accept ISO strings, epoch milliseconds, and MongoDB-style {"$date": {"$numberLong": "..."}}."""
    if v is None:
        return None
    if isinstance(v, dict):
        d = v.get("$date")
        if isinstance(d, dict):
            return datetime.datetime.fromtimestamp(int(d["$numberLong"]) / 1000, UTC)
        v = d
    if isinstance(v, (int, float)):
        return datetime.datetime.fromtimestamp(v / 1000, UTC)
    try:
        d = datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def slug(t):
    s = re.sub(r"[^a-z0-9]+", "-", (t or "untitled").lower()).strip("-")[:50].rstrip("-")
    return s or "untitled"


def cell(s):
    return " ".join(str(s).split()).replace("|", "\\|")


# ------------------------------------------------------------------ one conversation -> markdown
class Converter:
    def __init__(self, tz="UTC", human_label="User", assistant_label="Grok", max_assistant_chars=0):
        self.tz = ZoneInfo(tz) if (ZoneInfo and tz) else UTC
        self.human_label = human_label
        self.assistant_label = assistant_label
        self.max_assistant_chars = max_assistant_chars
        self.issues = collections.Counter()

    def fmt(self, d):
        return d.astimezone(self.tz).strftime("%Y-%m-%d %H:%M %Z") if d else ""

    def main_path(self, conv, responses):
        """Order responses by time; if the tree branches (edits / regenerations), follow parents
        back from the leaf response so only the final thread is shown."""
        rs = [r.get("response", r) for r in responses]
        for r in rs:
            r["_t"] = parse_time(r.get("create_time"))
        ids = {r.get("_id"): r for r in rs}
        kids = collections.defaultdict(list)
        for r in rs:
            kids[r.get("parent_response_id")].append(r)
        branched = any(len(v) > 1 for k, v in kids.items() if k in ids)
        note = ""
        if not branched:
            return sorted(rs, key=lambda r: r["_t"] or _MIN), note, False
        leaf = conv.get("leaf_response_id")
        if leaf not in ids:
            leaves = [r for r in rs if r.get("_id") not in kids] or rs
            leaf = max(leaves, key=lambda r: r["_t"] or _MIN).get("_id")
        path, cur, seen = [], ids[leaf], set()
        while cur is not None and cur.get("_id") not in seen:
            seen.add(cur.get("_id"))
            path.append(cur)
            cur = ids.get(cur.get("parent_response_id"))
        path.reverse()
        omitted = len(rs) - len(path)
        self.issues["branched"] += 1
        if omitted:
            note = (f"Conversation is branched (edits/regenerations); showing the main path to the "
                    f"final response. {omitted} response(s) on alternate branches omitted.")
        return path, note, True

    def render(self, obj):
        conv = obj.get("conversation", {})
        responses = obj.get("responses", [])
        path, note, branched = self.main_path(conv, responses)
        created = parse_time(conv.get("create_time"))
        modified = parse_time(conv.get("modify_time"))
        cid = str(conv.get("id", "unknown"))
        title = conv.get("title") or "(untitled)"
        date = (created or _MIN).astimezone(self.tz).strftime("%Y-%m-%d")
        filename = f"{date}_{slug(title)}_{cid[:8]}.md"
        human = [r for r in path if r.get("sender") == "human"]

        L = [f"# {title}", "",
             f"- **Conversation ID:** `{cid}`",
             f"- **Created:** {self.fmt(created)}",
             f"- **Modified:** {self.fmt(modified)}",
             f"- **Messages (shown / total in export):** {len(path)} / {len(responses)} "
             f"({len(human)} from the user)"]
        models = sorted({r.get("model") for r in path if r.get("model")})
        if models:
            L.append(f"- **Models:** {', '.join(models)}")
        if conv.get("summary"):
            L.append(f"- **Grok summary:** {conv['summary']}")
        attachments = sorted({a for r in path for a in (r.get("file_attachments") or []) if isinstance(a, str)})
        if attachments:
            L.append("- **Attached file/asset IDs (not copied):** " + ", ".join(f"`{a}`" for a in attachments))
        if note:
            L.append(f"- **Note:** {note}")
        L += ["", "---", ""]
        if not path:
            L.append("_This conversation has no messages in the export._")
            self.issues["empty_conversations"] += 1
        for r in path:
            is_human = r.get("sender") == "human"
            who = self.human_label if is_human else (
                f"{self.assistant_label} ({r['model']})" if r.get("model") else self.assistant_label)
            msg = r.get("message") or ""
            if not is_human and self.max_assistant_chars and len(msg) > self.max_assistant_chars:
                msg = msg[:self.max_assistant_chars] + (
                    f"\n\n> **[Truncated: original message was {len(msg):,} characters.]**")
                self.issues["truncated"] += 1
            if not msg.strip():
                msg = "_(empty message)_"
            L += [f"## {who} — {self.fmt(r['_t'])}", "", msg, ""]

        first_user = next((r.get("message") or "" for r in human), "")
        first_user = " ".join(re.sub(r"```.*?(```|$)", " [code] ", first_user, flags=re.S).split())
        meta = {
            "id": cid,
            "title": title,
            "created": created.isoformat() if created else None,
            "modified": modified.isoformat() if modified else None,
            "date": date,
            "file": "conversations/" + filename,
            "messages": len(path),
            "total_responses": len(responses),
            "user_messages": len(human),
            "branched": branched,
            "starred": bool(conv.get("starred")),
            "first_user_message": first_user[:200],
        }
        return filename, "\n".join(L).rstrip() + "\n", meta


# ------------------------------------------------------------------ driver
def convert(src, out, tz="UTC", human_label="User", assistant_label="Grok", max_assistant_chars=0):
    os.makedirs(os.path.join(out, "conversations"), exist_ok=True)
    conv = Converter(tz, human_label, assistant_label, max_assistant_chars)
    index, other_keys, seen = [], [], set()
    for kind, *rest in stream_export(src):
        if kind == "key":
            other_keys.append(rest[0])
            continue
        filename, text, meta = conv.render(rest[0])
        if filename in seen:  # extremely unlikely collision
            base, ext = os.path.splitext(filename)
            filename = f"{base}-{len(seen)}{ext}"
            meta["file"] = "conversations/" + filename
        seen.add(filename)
        with open(os.path.join(out, "conversations", filename), "w", encoding="utf-8") as f:
            f.write(text)
        index.append(meta)
    index.sort(key=lambda m: m["created"] or "")

    with open(os.path.join(out, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"count": len(index), "conversations": index}, f, indent=1, ensure_ascii=False)

    lines = ["# Grok conversations index", "", f"{len(index)} conversations.", ""]
    if index:
        lines.append(f"Range: {index[0]['date']} to {index[-1]['date']}.", )
    lines += ["", "| date | title | messages | file |", "|---|---|---|---|"]
    for m in reversed(index):
        star = " ⭐" if m["starred"] else ""
        lines.append(f"| {m['date']} | {cell(m['title'])}{star} | {m['messages']} | [{os.path.basename(m['file'])}]({m['file']}) |")
    with open(os.path.join(out, "INDEX.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return {"conversations": len(index), "other_top_level_keys": other_keys, "issues": dict(conv.issues)}


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="grok-export-to-markdown",
        description="Convert a Grok data export (backend.json / .json.gz) into one markdown file per conversation plus an index.")
    ap.add_argument("export", help="path to backend.json or backend.json.gz")
    ap.add_argument("-o", "--out", default="grok-markdown", help="output directory (default: grok-markdown)")
    ap.add_argument("--tz", default="UTC", help="timezone for timestamps, e.g. America/Chicago (default UTC)")
    ap.add_argument("--human-label", default="User", help="heading label for the user's messages")
    ap.add_argument("--assistant-label", default="Grok", help="heading label for assistant messages")
    ap.add_argument("--max-assistant-chars", type=int, default=0,
                    help="truncate assistant messages longer than this (0 = never)")
    a = ap.parse_args(argv)
    stats = convert(a.export, a.out, a.tz, a.human_label, a.assistant_label, a.max_assistant_chars)
    print(json.dumps(stats, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
