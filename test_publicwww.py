import email.utils
import io
import json
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import publicwww


class PublicWWWClientTests(unittest.TestCase):
    def test_parse_retry_after_numeric_and_http_date(self):
        self.assertEqual(publicwww._parse_retry_after("5"), 5)
        self.assertEqual(publicwww._parse_retry_after("1.2"), 2)
        future = datetime.now(timezone.utc) + timedelta(seconds=8)
        http_date = email.utils.format_datetime(future, usegmt=True)
        parsed = publicwww._parse_retry_after(http_date)
        self.assertTrue(1 <= parsed <= 10)
        self.assertEqual(publicwww._parse_retry_after("not-a-date", default=7), 7)

    def test_non_dict_json_error_payload_raises_publicwww_error(self):
        client = publicwww.Client(key="test-key")
        body = io.BytesIO(b'{"error": "upstream gateway failure"}')
        http_err = urllib.error.HTTPError(
            url="https://api.publicwww.com/v1/account",
            code=502,
            msg="Bad Gateway",
            hdrs={},
            fp=body,
        )
        with patch("urllib.request.urlopen", side_effect=http_err):
            with self.assertRaises(publicwww.PublicWWWError) as ctx:
                client.account()
        self.assertEqual(ctx.exception.status, 502)
        self.assertEqual(ctx.exception.message, "upstream gateway failure")

    def test_domains_file_utf8_bom_and_closed_handle(self):
        with tempfile.NamedTemporaryFile("wb", delete=False) as tf:
            tf.write("\ufeffexample.com\nhttps://example.org\n".encode("utf-8"))
            path = tf.name
        captured = {}

        def fake_create_cluster(self, query=None, domains=None, name=None, limit=None):
            captured["domains"] = domains
            return {"id": 1, "size": len(domains), "created": "2026-12-01", "name": name or "c1"}

        with patch.dict("os.environ", {"PUBLICWWW_KEY": "test-key"}):
            with patch.object(publicwww.Client, "create_cluster", fake_create_cluster):
                rc = publicwww.main(["cluster-create", "--domains-file", path, "--name", "c1"])
        self.assertEqual(rc, 0)
        self.assertEqual(captured["domains"], ["example.com", "https://example.org"])


if __name__ == "__main__":
    unittest.main()
