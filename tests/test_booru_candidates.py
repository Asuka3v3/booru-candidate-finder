"""Unit tests for booru_candidates.

Run from the repository root:

    python3 -m unittest discover -s tests -v

No network access is needed: API calls are mocked via unittest.mock and all
posts are in-memory fixtures shaped like Danbooru API responses.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from booru_candidates import (
    DANBOORU_API,
    USER_AGENT,
    fetch_danbooru,
    filter_candidates,
    load_seen_ids,
    main,
)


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


def _mock_urlopen_response(payload):
    resp = MagicMock()
    resp.read.return_value = json.dumps(payload).encode("utf-8")
    cm = MagicMock()
    cm.__enter__.return_value = resp
    cm.__exit__.return_value = False
    return cm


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

    def test_empty_or_missing_md5_are_not_deduplicated(self):
        posts = [
            post(1, "", "theresa_(arknights)"),
            post(2, "", "theresa_(arknights)"),
            {"id": 3, "md5": None, "tag_string": "theresa_(arknights)"},
            {"id": 4, "tag_string": "theresa_(arknights)"},
        ]
        got = filter_candidates(posts, set(), set())
        self.assertEqual([c["id"] for c in got], ["1", "2", "3", "4"])
        self.assertTrue(all(c["md5"] == "" for c in got))

    def test_missing_fields_tolerance(self):
        posts = [
            {"md5": "no_id", "tag_string": "theresa_(arknights)"},
            {"id": "", "md5": "empty_id", "tag_string": "theresa_(arknights)"},
            {"id": 10},
            {
                "id": 11,
                "md5": None,
                "tag_string": None,
                "tag_string_artist": None,
                "rating": None,
                "score": None,
                "source": None,
            },
        ]
        got = filter_candidates(posts, {"maid"}, set())
        self.assertEqual([c["id"] for c in got], ["10", "11"])
        for item in got:
            self.assertEqual(item["artist"], "")
            self.assertEqual(item["rating"], "")
            self.assertIsNone(item["score"])
            self.assertEqual(item["md5"], "")
            self.assertEqual(item["source_candidate"], "")
            self.assertEqual(item["tags"], [])
        self.assertEqual(got[0]["post_url"], "https://danbooru.donmai.us/posts/10")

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
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write("delivered: https://danbooru.donmai.us/posts/1234567\nshort 42\n")
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), {"1234567"})
        finally:
            os.unlink(path)

    def test_reads_utf8_chinese_seen_file(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write("已收录：https://danbooru.donmai.us/posts/1234567（特蕾西娅）\n备注 765432 短号 12345\n")
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), {"1234567", "765432"})
        finally:
            os.unlink(path)

    def test_missing_file_returns_empty_set(self):
        self.assertEqual(load_seen_ids("/nonexistent/SEEN.md"), set())
        self.assertEqual(load_seen_ids(""), set())

    def test_non_utf8_seen_file_returns_empty_set(self):
        # A GBK/UTF-16 registry must be ignored like a missing file,
        # not crash with UnicodeDecodeError.
        with tempfile.NamedTemporaryFile("wb", suffix=".md", delete=False) as f:
            f.write("已收录：1234567\n".encode("gbk"))
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), set())
        finally:
            os.unlink(path)

    def test_ids_adjacent_to_cjk_or_prefix_are_read(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write("已收录1234567 post_7654321\n")
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), {"1234567", "7654321"})
        finally:
            os.unlink(path)

    def test_long_digit_runs_match_whole_not_truncated(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write("long 123456789012 short 12345\n")
            path = f.name
        try:
            self.assertEqual(load_seen_ids(path), {"123456789012"})
        finally:
            os.unlink(path)

    def test_seen_file_handle_is_closed(self):
        class TrackingFile(io.StringIO):
            def __init__(self, text):
                super().__init__(text)
                self.close_called = False

            def close(self):
                self.close_called = True
                super().close()

        handle = TrackingFile("已收录 1234567\n")
        with patch("builtins.open", return_value=handle):
            self.assertEqual(load_seen_ids("SEEN.md"), {"1234567"})
        self.assertTrue(handle.close_called)


class FetchDanbooruTest(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_fetch_danbooru_builds_request_and_parses_json(self, mock_urlopen):
        payload = [post(1001, "abc", "theresa_(arknights)")]
        mock_urlopen.return_value = _mock_urlopen_response(payload)

        got = fetch_danbooru("theresa_(arknights) lingerie", 25)

        self.assertEqual(got, payload)
        mock_urlopen.assert_called_once()
        req = mock_urlopen.call_args.args[0]
        kwargs = mock_urlopen.call_args.kwargs
        self.assertTrue(req.full_url.startswith(f"{DANBOORU_API}?"))
        query = urllib.parse.parse_qs(urllib.parse.urlparse(req.full_url).query)
        self.assertEqual(query, {"tags": ["theresa_(arknights) lingerie"], "limit": ["25"]})
        self.assertEqual(req.get_header("User-agent"), USER_AGENT)
        self.assertEqual(kwargs.get("timeout"), 30)


class MainTest(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_main_outputs_jsonl_and_applies_filters(self, mock_urlopen):
        api_posts = [
            post(1000001, "aaa", "theresa_(arknights) lingerie"),
            post(1000002, "bbb", "theresa_(arknights) maid"),
            post(
                1000003,
                "ccc",
                "theresa_(arknights) lingerie",
                artist="画师A",
                rating="q",
                score=42,
                source="https://x.com/a/status/9",
            ),
        ]
        mock_urlopen.return_value = _mock_urlopen_response(api_posts)

        with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".md", delete=False) as f:
            f.write("已跳过 1000001\n")
            seen_path = f.name

        stdout, stderr = io.StringIO(), io.StringIO()
        try:
            argv = [
                "booru_candidates.py",
                "--tags",
                "theresa_(arknights)",
                "--exclude",
                "maid,ai_generated",
                "--limit",
                "10",
                "--seen",
                seen_path,
            ]
            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                main()
        finally:
            os.unlink(seen_path)

        lines = stdout.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("画师A", lines[0])
        record = json.loads(lines[0])
        self.assertEqual(record["id"], "1000003")
        self.assertEqual(record["artist"], "画师A")
        self.assertEqual(record["score"], 42)
        self.assertEqual(stderr.getvalue().strip(), "# candidates from 3 posts")

    @patch("urllib.request.urlopen")
    def test_main_pins_stdout_to_utf8(self, mock_urlopen):
        # Simulate Windows redirection: stdout starts as ASCII, main()
        # must reconfigure it to UTF-8 so CJK artist names survive.
        mock_urlopen.return_value = _mock_urlopen_response(
            [post(1000003, "ccc", "theresa_(arknights) lingerie", artist="画师A")]
        )
        raw = io.BytesIO()
        fake_stdout = io.TextIOWrapper(raw, encoding="ascii", newline="\n")
        stderr = io.StringIO()
        with patch.object(sys, "argv", ["booru_candidates.py"]), \
                patch.object(sys, "stdout", fake_stdout), \
                contextlib.redirect_stderr(stderr):
            main()
        fake_stdout.flush()
        self.assertEqual(fake_stdout.encoding, "utf-8")
        record = json.loads(raw.getvalue().decode("utf-8").splitlines()[0])
        self.assertEqual(record["artist"], "画师A")
        fake_stdout.detach()

    @patch("urllib.request.urlopen")
    def test_main_self_test_skips_network(self, mock_urlopen):
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["booru_candidates.py", "--self-test"]), contextlib.redirect_stdout(stdout):
            main()
        mock_urlopen.assert_not_called()
        self.assertIn("self-test ok", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
