# Examples

All examples query public post *metadata* only — the tool never downloads
images. Output is one JSON object per line, ready to pipe into `jq` or a
review checklist.

## 1. Basic character search

```bash
python3 booru_candidates.py --tags "theresa_(arknights) lingerie" --limit 50
```

## 2. Exclude tags you never want to see

The default exclusion list is `maid,ai_generated`. Override it any time:

```bash
python3 booru_candidates.py \
  --tags "theresa_(arknights)" \
  --exclude "maid,ai_generated,comic" \
  --limit 100
```

## 3. Deduplicate against a registry of already-seen posts

Keep a plain-text registry (any file containing post IDs, e.g. a Markdown
list of delivered links) and pass it with `--seen` — those posts are
skipped, and duplicates by file MD5 are removed automatically:

```bash
python3 booru_candidates.py --tags "theresa_(arknights)" --seen SEEN.md > candidates.jsonl
```

## 4. Inspect the output

```bash
python3 booru_candidates.py --tags "theresa_(arknights)" --limit 20 \
  | jq '{id, artist, score, post_url, source_candidate}'
```

Each candidate includes the Danbooru post URL and, when Danbooru records
one, a `source_candidate` pointing at the original post (often the
artist's X or Pixiv). Treat source candidates as *unverified* until you
have opened them — IDs harvested from metadata can be stale or wrong.

## 5. Run the built-in self-test (no network)

```bash
python3 booru_candidates.py --self-test
python3 -m unittest discover -s tests -v
```
