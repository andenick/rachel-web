# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
HTTP download helpers with retry + integrity check.
Single point for all L## load scripts to use.
"""

from __future__ import annotations
import hashlib
import time
from pathlib import Path
from typing import Optional, Dict

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


DEFAULT_TIMEOUT = 120  # seconds
DEFAULT_RETRIES = 4
DEFAULT_BACKOFF = 2.0  # base for exponential
USER_AGENT = "Rachel-AnuData/2.0 (climate data aggregator)"


def _make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(
        total=DEFAULT_RETRIES,
        backoff_factor=DEFAULT_BACKOFF,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=frozenset(["GET", "HEAD"]),
    )
    s.mount("http://", HTTPAdapter(max_retries=retry))
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers["User-Agent"] = USER_AGENT
    return s


def http_get_bytes(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> bytes:
    """Fetch URL and return raw bytes. Retries are handled by the session."""
    s = _make_session()
    r = s.get(url, headers=headers, timeout=timeout)
    r.raise_for_status()
    return r.content


def http_download_to_file(
    url: str,
    out_path: Path,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = DEFAULT_TIMEOUT,
    chunk_size: int = 1 << 20,  # 1 MiB
    expected_min_bytes: Optional[int] = None,
) -> Path:
    """
    Stream a URL to a file. Suitable for large NetCDF / parquet downloads.
    Validates expected_min_bytes if given.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_path.with_suffix(out_path.suffix + ".part")
    s = _make_session()
    with s.get(url, headers=headers, timeout=timeout, stream=True) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", "0")) or None
        bytes_written = 0
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(chunk_size=chunk_size):
                if not chunk:
                    continue
                fh.write(chunk)
                bytes_written += len(chunk)
        if total is not None and bytes_written != total:
            tmp.unlink(missing_ok=True)
            raise IOError(
                f"Incomplete download: got {bytes_written} bytes, expected {total}"
            )
        if expected_min_bytes is not None and bytes_written < expected_min_bytes:
            tmp.unlink(missing_ok=True)
            raise IOError(
                f"Suspiciously small download: {bytes_written} bytes < min {expected_min_bytes}"
            )
    tmp.replace(out_path)
    return out_path


def md5_of_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
