# ---------------------------------------------------------------------------
# Public replication package (anu/) - adapted from the Rachel AnuData pipeline.
# All sources are public (see ../dpr/ and series_registry.json); credentials,
# where a source needs them, are read from environment variables only.
# Paths are self-relative: scripts write under anu/data/.
# ---------------------------------------------------------------------------
"""
Provenance stamping. Records every L## extraction + P## processing + M## merge.

Provenance log: data/raw/_provenance.jsonl (append-only).
Merge stamps: stored as columns in merged parquet (source_id, extracted_at, processed_at).
"""

from __future__ import annotations
import datetime as dt
import json
from pathlib import Path
from typing import Iterable, Optional, Dict, Any

import pandas as pd


_ANUDATA_ROOT = Path(__file__).resolve().parents[2]
_PROVENANCE_LOG = _ANUDATA_ROOT / "data" / "raw" / "_provenance.jsonl"


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def stamp_extraction(
    source_id: str,
    url: str,
    out_path: Path,
    n_bytes: Optional[int] = None,
    md5: Optional[str] = None,
    notes: Optional[str] = None,
) -> None:
    """Record a single L## download into the provenance log."""
    entry: Dict[str, Any] = {
        "event": "extraction",
        "ts_utc": _utc_now_iso(),
        "source_id": source_id,
        "url": url,
        "out_path": str(out_path),
        "n_bytes": n_bytes if n_bytes is not None else (out_path.stat().st_size if Path(out_path).exists() else None),
        "md5": md5,
    }
    if notes:
        entry["notes"] = notes
    _PROVENANCE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(_PROVENANCE_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def stamp_processed(
    series_id: str,
    source_ids: Iterable[str],
    in_paths: Iterable[Path],
    out_path: Path,
    n_rows: int,
    notes: Optional[str] = None,
) -> None:
    entry: Dict[str, Any] = {
        "event": "processed",
        "ts_utc": _utc_now_iso(),
        "series_id": series_id,
        "source_ids": list(source_ids),
        "in_paths": [str(p) for p in in_paths],
        "out_path": str(out_path),
        "n_rows": n_rows,
    }
    if notes:
        entry["notes"] = notes
    _PROVENANCE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(_PROVENANCE_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def attach_provenance_columns(
    df: pd.DataFrame,
    source_ids: Iterable[str],
    extracted_at: Optional[str] = None,
) -> pd.DataFrame:
    """Add source_id, extracted_at, processed_at columns to a DataFrame."""
    df = df.copy()
    df["source_id"] = ",".join(sorted(set(source_ids)))
    df["extracted_at"] = extracted_at or _utc_now_iso()
    df["processed_at"] = _utc_now_iso()
    return df


def read_provenance_log() -> pd.DataFrame:
    if not _PROVENANCE_LOG.exists():
        return pd.DataFrame()
    rows = []
    with open(_PROVENANCE_LOG, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return pd.DataFrame(rows)
