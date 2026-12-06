"""Unit tests for booru_candidates.filter_candidates / load_seen_ids.

Run from the repository root:

    python3 -m unittest discover -s tests -v

No network access is needed: all posts are in-memory fixtures shaped like
Danbooru API responses.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from booru_candidates import filter_candidates, load_seen_ids


def post(pid, md5, tags, artist="artist", rating="q", score=1, source=""):
    return {
        "id": pid,
        "md5": md5,
        "tag_string": tags,
        "tag_string_artist": artist,
        "rating": rating,
        "score": score,
        "source": source,
    }


class FilterCandidatesTest(unittest.TestCase):
    def test_excluded_tags_are_filtered(self):
        posts = [
            post(1, "aaa", "theresa_(arknights) lingerie"),
            post(2, "bbb", "theresa_(arknights) maid"),
        ]
        got = filter_candidates(posts, {"maid"}, set())
        self.assertEqual([c["id"] for c in got], ["1"])

    def test_md5_duplicates_are_deduplicated(self):
        posts = [
            post(1, "aaa", "theresa_(arknights)"),
            post(2, "aaa", "theresa_(arknights)"),
        ]
        got = filter_candidates(posts, set(), set())
        self.assertEqual(len(got), 1)

    def test_seen_ids_are_skipped(self):
        posts = [post(1, "aaa", "x"), post(2, "bbb", "x")]
        got = filter_candidates(posts, set(), {"1"})
        self.assertEqual([c["id"] for c in got], ["2"])

    def test_output_shape(self):
        got = filter_candidates(
            [post(7, "abc", "b_tag a_tag", artist="someone", source="https://x.com/a/status/1")],
            set(),
            set(),
        )
        self.assertEqual(got[0]["post_url"], "https://danbooru.donmai.us/posts/7")
        self.assertEqual(got[0]["artist"], "someone")
        self.assertEqual(got[0]["tags"], ["a_tag", "b_tag"])  # sorted
        self.assertEqual(got[0]["source_candidate"], "https://x.com/a/status/1")


class LoadSeenIdsTest(unittest.TestCase):
    def test_reads_long_numbers_from_registry_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as f:
            f.write("delivered: https://danbooru.donmai.us/posts/1234567\nshort 42\n")
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), {"1234567"})
        finally:
            os.unlink(path)

    def test_missing_file_returns_empty_set(self):
        self.assertEqual(load_seen_ids("/nonexistent/SEEN.md"), set())
        self.assertEqual(load_seen_ids(""), set())


if __name__ == "__main__":
    unittest.main()
