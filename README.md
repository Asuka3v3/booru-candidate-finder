# booru-candidate-finder

A small, zero-dependency Python tool for collecting and deduplicating
candidate posts from the Danbooru public API.

Built for fan-art research workflows: query by character/tag combinations,
filter out unwanted tags, deduplicate by post ID and MD5, and export a
clean **JSONL** (JSON Lines) candidate list for manual review.

## Features

- Queries the Danbooru public JSON API (no API key required for public posts)
- Tag-based filtering with a configurable exclusion list (defaults to `maid,ai_generated`)
- Deduplication by file MD5 (skipping empty MD5s) and against a `--seen` registry file
- **JSONL** output on `stdout` (one JSON object per line, UTF-8) for piping into `jq` or review scripts
- No third-party dependencies — Python standard library only

## Usage

```bash
python3 booru_candidates.py --tags "theresa_(arknights)" --limit 50
```

See `python3 booru_candidates.py --help` for CLI options, or check
[examples/EXAMPLES.md](examples/EXAMPLES.md) for common workflows.

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--tags` | `"theresa_(arknights) lingerie"` | Space-separated Danbooru search query tags. |
| `--exclude` | `"maid,ai_generated"` | Comma-separated tags to exclude from results. |
| `--limit` | `50` | Maximum number of posts to fetch (`int`). |
| `--seen` | `""` | Path to a UTF-8 text/Markdown registry file of already-seen post IDs. |
| `--self-test` | `False` | Run the built-in offline filter self-test and exit without network requests. |

### How `--seen` works

When `--seen <path>` is provided, the file is read as UTF-8 and all 6+ digit
numbers (`(?<!\d)\d{6,}(?!\d)`, such as Danbooru post URLs or plain IDs,
including IDs written directly against CJK text or prefixes like `post_`) are
extracted into a skip set. Any fetched post whose `id` matches is omitted from
output. If the file does not exist, cannot be read, or is not valid UTF-8, it
is safely ignored as an empty set.

## Output Format (JSONL)

Each candidate is printed to `stdout` as a single JSON line (`ensure_ascii=False`),
followed by a `# candidates from <N> posts` summary on `stderr`.

Example line (formatted for readability; actual output is one compact JSON object per line):

```json
{
  "platform": "danbooru",
  "id": "1234567",
  "post_url": "https://danbooru.donmai.us/posts/1234567",
  "artist": "example_artist",
  "rating": "q",
  "score": 42,
  "md5": "d41d8cd98f00b204e9800998ecf8427e",
  "source_candidate": "https://x.com/example_artist/status/1234567890",
  "tags": ["lingerie", "theresa_(arknights)"]
}
```

Fields:

- `platform`: Source platform (`"danbooru"`).
- `id`: Danbooru post ID as a string.
- `post_url`: Direct URL to the Danbooru post.
- `artist`: `tag_string_artist` value (or `""`).
- `rating`: Danbooru content rating (`"g"`, `"s"`, `"q"`, `"e"`, or `""`).
- `score`: Post score (`int` or `null`).
- `md5`: File MD5 hash (or `""`; duplicate non-empty MD5s are removed).
- `source_candidate`: Raw `source` metadata URL/text (or `""`) — treat as unverified until opened.
- `tags`: Sorted list of post tags.

## Self-Test & Unit Tests

Run the built-in offline smoke test and the full unit test suite (no network required):

```bash
python3 booru_candidates.py --self-test
python3 -m unittest discover -s tests -v
```

## Notes

- Respect Danbooru's API etiquette: keep request rates modest.
- This tool collects metadata only; it does not download images.

## License

MIT
