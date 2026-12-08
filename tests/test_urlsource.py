"""Reading tables from links: Google Sheets links, published sheets, plain files; refusals (no network)."""

import contextlib
import io
import pathlib
import socket
import unittest
import urllib.error
from unittest import mock

from data_kondo.__main__ import main
from data_kondo.urlsource import LinkError, load_link, resolve_link

EX = pathlib.Path(__file__).resolve().parent.parent / "examples"
SHEET_ID = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789"


def public(host, port, proto=0):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("142.250.0.1", port))]


def private(host, port, proto=0):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", port))]


class Resp:
    def __init__(self, body, ctype):
        self.body, self.headers = body, {"Content-Type": ctype}

    def read(self, n=-1):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Opener:
    def __init__(self, body=b"", ctype="text/csv", error=None):
        self.body, self.ctype, self.error, self.urls = body, ctype, error, []

    def open(self, req, timeout=0):
        self.urls.append(req.full_url)
        if self.error:
            raise self.error
        return Resp(self.body, self.ctype)


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.net = mock.patch("urllib.request.urlopen", side_effect=AssertionError("no network"))
        self.net.start()

    def tearDown(self):
        self.net.stop()

    def test_google_links_become_csv_exports(self):
        url, ext = resolve_link(f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=123")
        self.assertEqual(
            (url, ext), (f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid=123", ".csv")
        )
        url, _ = resolve_link(f"https://docs.google.com/spreadsheets/d/e/{SHEET_ID}/pubhtml")
        self.assertEqual(url, f"https://docs.google.com/spreadsheets/d/e/{SHEET_ID}/pub?output=csv")
        self.assertEqual(resolve_link("https://x.example.com/data/export.xlsx")[1], ".xlsx")

    def test_reads_csv_and_excel(self):
        op = Opener(b"Name,Email\nAnn,ANN@X.COM\n")
        text = load_link(f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit", opener=op, resolve=public)
        self.assertEqual(text.splitlines()[0], "Name,Email")
        self.assertIn("export?format=csv", op.urls[0])
        xlsx = Opener(
            (EX / "customers.xlsx").read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        text = load_link("https://files.example.com/download?id=7", opener=xlsx, resolve=public)
        self.assertIn("Signed up", text.splitlines()[0])  # format taken from the Content-Type

    def test_refusals(self):
        for url in ("http://example.com/a.csv", "ftp://example.com/a.csv", "file:///etc/passwd"):
            with self.assertRaises(LinkError):
                load_link(url, opener=Opener(), resolve=public)
        with self.assertRaisesRegex(LinkError, "not a public address"):
            load_link("https://intranet.example.com/a.csv", opener=Opener(), resolve=private)
        with self.assertRaisesRegex(LinkError, "web page"):
            load_link("https://example.com/a", opener=Opener(b"<html>", "text/html"), resolve=public)
        err = urllib.error.HTTPError("u", 403, "no", {}, io.BytesIO(b""))
        with self.assertRaisesRegex(LinkError, "Anyone with the link"):
            load_link(
                f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit", opener=Opener(error=err), resolve=public
            )

    def test_cli_needs_exactly_one_source(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["profile"]), 2)
            self.assertEqual(main(["profile", str(EX / "customers.csv"), "--url", "https://x.example.com/a.csv"]), 2)
        with (
            mock.patch("data_kondo.urlsource._check_public"),
            mock.patch("urllib.request.OpenerDirector.open", return_value=Resp(b"a,b\n1,2\n", "text/csv")),
            contextlib.redirect_stdout(out),
        ):
            self.assertEqual(main(["profile", "--url", "https://x.example.com/a.csv"]), 0)
        self.assertIn("1 rows, 2 columns", out.getvalue())


if __name__ == "__main__":
    unittest.main()
