# booru-candidate-finder

A small, zero-dependency Python tool for collecting and deduplicating
candidate posts from the Danbooru public API.

Built for fan-art research workflows: query by character/tag combinations,
filter out unwanted tags, deduplicate by post ID and MD5, and export a
clean candidate list for manual review.

## Features

- Queries the Danbooru public JSON API (no API key required for public posts)
- Tag-based filtering with an exclusion list
- Deduplication by post ID and file MD5
- Plain JSON/CSV-friendly output for downstream review tools
- No third-party dependencies — standard library only

## Usage

```bash
python3 booru_candidates.py --tags "theresa_(arknights)" --limit 50
```

See `python3 booru_candidates.py --help` for all options.

## Notes

- Respect Danbooru's API etiquette: keep request rates modest.
- This tool collects metadata only; it does not download images.

## License

MIT
