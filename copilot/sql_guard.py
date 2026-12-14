"""Safety checks for LLM-generated SQL: one read-only query, with a row limit."""
from __future__ import annotations

import re

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|detach|copy|pragma|install|load|"
    r"export|import|call|set|truncate|replace|grant|vacuum|checkpoint)\b",
    re.IGNORECASE,
)
FILE_FUNCS = re.compile(r"\b(read_csv\w*|read_parquet|read_json\w*|glob|read_text|read_blob)\s*\(", re.I)


class UnsafeSQL(ValueError):
    pass


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    return re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)


def check(sql: str, max_rows: int = 200) -> str:
    """Return a cleaned, limited query or raise UnsafeSQL."""
    s = _strip_comments(sql).strip().rstrip(";").strip()
    if not s:
        raise UnsafeSQL("empty query")
    if ";" in s:
        raise UnsafeSQL("only one statement is allowed")
    if not re.match(r"^(select|with)\b", s, re.I):
        raise UnsafeSQL("query must start with SELECT or WITH")
    # ignore keywords inside string literals
    no_strings = re.sub(r"'(?:[^']|'')*'", "''", s)
    m = FORBIDDEN.search(no_strings)
    if m:
        raise UnsafeSQL(f"forbidden keyword: {m.group(0)}")
    if FILE_FUNCS.search(no_strings):
        raise UnsafeSQL("file access functions are not allowed")
    if not re.search(r"\blimit\s+\d+\s*$", s, re.I):
        s = f"{s}\nLIMIT {max_rows}"  # appended (not wrapped) so ORDER BY is kept
    return s
