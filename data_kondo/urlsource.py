"""Read a table straight from a link: a Google Sheet, a sheet "published to the web", or any https file.

- A Google Sheets link (`/spreadsheets/d/<id>/edit#gid=<tab>`) is fetched as that tab's CSV export; the sheet
  must be shared as "Anyone with the link can view".
- A published sheet (`/spreadsheets/d/e/<id>/pubhtml`) is fetched with `output=csv`.
- Any other https link is fetched as-is; its format comes from the file name or the Content-Type.

The hosted API fetches links on a caller's behalf, so only https on public hosts is allowed, every redirect is
checked the same way, and downloads stop at MAX_BYTES.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
import tempfile
import urllib.error
import urllib.parse
import urllib.request

from .formats import load_table

MAX_BYTES = 20 * 1024 * 1024
SHEET = re.compile(r"^https://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]{20,})")
PUBLISHED = re.compile(r"^https://docs\.google\.com/spreadsheets/d/e/([A-Za-z0-9_-]{20,})")
TYPES = {
    "text/csv": ".csv",
    "text/tab-separated-values": ".tsv",
    "application/json": ".json",
    "application/x-ndjson": ".jsonl",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
}


class LinkError(ValueError):
    pass


def _check_public(url: str, resolve=None):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise LinkError("only https links can be read")
    try:
        infos = (resolve or socket.getaddrinfo)(parts.hostname, parts.port or 443, proto=socket.IPPROTO_TCP)
    except OSError:
        raise LinkError(f"{parts.hostname} does not resolve") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            raise LinkError(f"{parts.hostname} is not a public address")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def resolve_link(url: str) -> tuple[str, str | None]:
    """(download URL, format extension or None) for a link a person would copy from their browser."""
    url = url.strip()
    m = PUBLISHED.match(url)
    if m:
        gid = re.search(r"[#&?]gid=(\d+)", url)
        return (
            f"https://docs.google.com/spreadsheets/d/e/{m.group(1)}/pub?output=csv"
            + (f"&gid={gid.group(1)}" if gid else "")
        ), ".csv"
    m = SHEET.match(url)
    if m:
        gid = re.search(r"[#&?]gid=(\d+)", url)
        return (
            f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv"
            + (f"&gid={gid.group(1)}" if gid else "")
        ), ".csv"
    ext = os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower()
    return url, ext if ext in (".csv", ".tsv", ".json", ".jsonl", ".ndjson", ".xlsx", ".txt") else None


def fetch(url: str, opener=None, resolve=None) -> tuple[bytes, str]:
    _check_public(url, resolve)
    req = urllib.request.Request(url, headers={"User-Agent": "data-kondo"})
    try:
        with (opener or urllib.request.build_opener(_Redirects)).open(req, timeout=30) as r:
            body = r.read(MAX_BYTES + 1)
            ctype = (r.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    except urllib.error.HTTPError as e:
        with e:
            hint = " (is the sheet shared as 'Anyone with the link can view'?)" if e.code in (401, 403) else ""
            raise LinkError(f"the link answered {e.code}{hint}") from None
    except (urllib.error.URLError, OSError) as e:
        raise LinkError(f"could not read the link: {e}") from None
    if len(body) > MAX_BYTES:
        raise LinkError(f"the file is over {MAX_BYTES // (1024 * 1024)} MB")
    if ctype == "text/html":
        raise LinkError("the link returned a web page, not a table (for a sheet, share it with 'Anyone with the link')")
    return body, ctype


def load_link(url: str, sheet: str | None = None, opener=None, resolve=None) -> str:
    """The table at a link, as CSV text (same formats as files)."""
    target, ext = resolve_link(url)
    body, ctype = fetch(target, opener, resolve)
    ext = ext or TYPES.get(ctype, ".csv")
    with tempfile.TemporaryDirectory(prefix="kondo-") as tmp:
        path = os.path.join(tmp, "table" + (".csv" if ext == ".txt" else ext))
        with open(path, "wb") as fh:
            fh.write(body)
        return load_table(path, sheet)
