"""Safe bracket-quoted identifiers for T-SQL (config-driven column/table names)."""

from __future__ import annotations


def _part(s: str) -> str:
    t = s.strip().strip("[]")
    if not t or not all(c.isalnum() or c == "_" for c in t):
        raise ValueError(f"Invalid SQL identifier segment: {s!r}")
    return t


def qualify_table(three_part: str) -> str:
    """Turn `asset_master.assets_hierarchy` into `[asset_master].[assets_hierarchy]`."""
    parts = three_part.split(".")
    return ".".join(f"[{_part(p)}]" for p in parts)


def bracket(col: str) -> str:
    return f"[{_part(col)}]"
