#!/usr/bin/env python3
"""Booru candidate fetcher for similar_fanart_search.

Stdlib only, no cookies, no downloads: queries the public Danbooru JSON API
for post metadata, filters excluded tags, deduplicates by md5 and against
SEEN.md, and prints candidates as JSON lines. Source links in the output are
candidates only -- they still must pass the skill's open-and-verify gate.

Inspired by pybooru / gallery-dl extractor design; written from scratch so no
third-party install is needed.
"""
import argparse
import json
import re
import sys
import urllib.parse
import urllib.request

DANBOORU_API = "https://danbooru.donmai.us/posts.json"
USER_AGENT = "similar-fanart-search/2.1 (personal agent; metadata only)"


def fetch_danbooru(tags, limit):
    params = urllib.parse.urlencode({"tags": tags, "limit": limit})
    req = urllib.request.Request(
        f"{DANBOORU_API}?{params}", headers={"User-Agent": USER_AGENT}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_seen_ids(path):
    if not path:
        return set()
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return set()
    return set(re.findall(r"(?<!\d)\d{6,}(?!\d)", text))


def filter_candidates(posts, exclude_tags, seen_ids):
    out, seen_md5 = [], set()
    for p in posts:
        pid = str(p.get("id", ""))
        tags = set((p.get("tag_string") or "").split())
        if not pid or pid in seen_ids:
            continue
        if tags & exclude_tags:
            continue
        md5 = p.get("md5") or ""
        if md5 and md5 in seen_md5:
            continue
        seen_md5.add(md5)
        out.append(
            {
                "platform": "danbooru",
                "id": pid,
                "post_url": f"https://danbooru.donmai.us/posts/{pid}",
                "artist": p.get("tag_string_artist") or "",
                "rating": p.get("rating") or "",
                "score": p.get("score"),
                "md5": md5,
                "source_candidate": p.get("source") or "",
                "tags": sorted(tags),
            }
        )
    return out


def self_test():
    posts = [
        {"id": 1, "md5": "aaa", "tag_string": "theresa_(arknights) lingerie",
         "tag_string_artist": "a", "rating": "e", "score": 5, "source": "https://x.com/a/status/1"},
        {"id": 2, "md5": "bbb", "tag_string": "theresa_(arknights) maid lingerie",
         "tag_string_artist": "b", "rating": "e", "score": 5, "source": ""},
        {"id": 3, "md5": "aaa", "tag_string": "theresa_(arknights) lingerie",
         "tag_string_artist": "a", "rating": "e", "score": 5, "source": ""},
        {"id": 4, "md5": "ccc", "tag_string": "theresa_(arknights) ai_generated",
         "tag_string_artist": "c", "rating": "e", "score": 5, "source": ""},
        {"id": 5, "md5": "ddd", "tag_string": "theresa_(arknights) tattoo",
         "tag_string_artist": "d", "rating": "q", "score": 3, "source": ""},
    ]
    got = filter_candidates(posts, {"maid", "ai_generated"}, {"5"})
    assert [c["id"] for c in got] == ["1"], got
    print("self-test ok: maid/ai filtered, md5 dedup, seen-id dedup")


def main():
    # JSONL output is UTF-8 (ensure_ascii=False); pin stdout so Windows
    # redirection does not fall back to the ANSI code page.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--tags",
        default="theresa_(arknights) lingerie",
        help="Space-separated Danbooru search tags (default: %(default)s)",
    )
    ap.add_argument(
        "--exclude",
        default="maid,ai_generated",
        help="Comma-separated tags to exclude from results (default: %(default)s)",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Maximum number of posts to fetch per query (default: %(default)s)",
    )
    ap.add_argument(
        "--seen",
        default="",
        help="Path to a UTF-8 text/Markdown file of already-seen post IDs (6+ digits) to skip",
    )
    ap.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in offline filter self-test and exit",
    )
    args = ap.parse_args()
    if args.self_test:
        self_test()
        return
    posts = fetch_danbooru(args.tags, args.limit)
    exclude = {t.strip() for t in args.exclude.split(",") if t.strip()}
    for cand in filter_candidates(posts, exclude, load_seen_ids(args.seen)):
        print(json.dumps(cand, ensure_ascii=False))
    print(f"# candidates from {len(posts)} posts", file=sys.stderr)


if __name__ == "__main__":
    main()
