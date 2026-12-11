"""Pure-stdlib developer utility engines for devbox-kit."""

from __future__ import annotations

import base64
import difflib
import hashlib
import json
import re
import secrets
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any


# --- 1. JSON Studio ---

def format_json(raw: str, *, indent: int = 2, sort_keys: bool = False, minify: bool = False) -> dict[str, Any]:
    """Validate and format (or minify) a JSON string."""
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {
            "valid": False,
            "error": f"{exc.msg} (line {exc.lineno}, column {exc.colno})",
            "line": exc.lineno,
            "column": exc.colno,
        }

    if minify:
        formatted = json.dumps(parsed, separators=(",", ":"), sort_keys=sort_keys, ensure_ascii=False)
    else:
        formatted = json.dumps(parsed, indent=indent, sort_keys=sort_keys, ensure_ascii=False)

    return {
        "valid": True,
        "output": formatted,
        "type": type(parsed).__name__,
        "size_bytes": len(formatted.encode("utf-8")),
    }


# --- 2. Regex Tester ---

def test_regex(pattern: str, text: str, flags_str: str = "") -> dict[str, Any]:
    """Run a regular expression against text and return matches with spans and groups."""
    flags = 0
    if "i" in flags_str:
        flags |= re.IGNORECASE
    if "m" in flags_str:
        flags |= re.MULTILINE
    if "s" in flags_str:
        flags |= re.DOTALL

    try:
        compiled = re.compile(pattern, flags)
    except re.error as exc:
        return {"valid": False, "error": str(exc), "matches": [], "count": 0}

    matches: list[dict[str, Any]] = []
    for m in compiled.finditer(text):
        matches.append(
            {
                "match": m.group(0),
                "start": m.start(),
                "end": m.end(),
                "groups": list(m.groups()),
                "named_groups": m.groupdict(),
            }
        )
    return {"valid": True, "count": len(matches), "matches": matches}


# --- 3. JWT Decoder & Inspector ---

def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def decode_jwt(token: str) -> dict[str, Any]:
    """Locally decode a JWT's header and payload without verifying the signature."""
    cleaned = token.strip()
    if cleaned.lower().startswith("bearer "):
        cleaned = cleaned[7:].strip()

    parts = cleaned.split(".")
    if len(parts) not in (2, 3):
        return {"valid": False, "error": "JWT must have 3 dot-separated parts (header.payload.signature)."}

    try:
        header = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
        payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except Exception as exc:
        return {"valid": False, "error": f"Failed to decode JWT segments: {exc}"}

    now = datetime.now(timezone.utc)
    timestamps: dict[str, str] = {}
    for key in ("iat", "exp", "nbf"):
        val = payload.get(key)
        if isinstance(val, (int, float)):
            timestamps[key] = datetime.fromtimestamp(val, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    expired: bool | None = None
    if isinstance(payload.get("exp"), (int, float)):
        expired = datetime.fromtimestamp(payload["exp"], tz=timezone.utc) < now

    return {
        "valid": True,
        "header": header,
        "payload": payload,
        "signature_present": len(parts) == 3 and bool(parts[2]),
        "timestamps": timestamps,
        "expired": expired,
    }


# --- 4. Cron Expression Parser & Next Runs ---

def _parse_cron_field(expr: str, min_val: int, max_val: int) -> set[int]:
    values: set[int] = set()
    for part in expr.split(","):
        part = part.strip()
        if not part:
            raise ValueError("Empty cron field segment.")
        step = 1
        if "/" in part:
            base, step_str = part.split("/", 1)
            step = int(step_str)
            if step <= 0:
                raise ValueError(f"Step must be > 0, got {step}")
        else:
            base = part

        if base == "*":
            start, end = min_val, max_val
        elif "-" in base:
            s_str, e_str = base.split("-", 1)
            start, end = int(s_str), int(e_str)
        else:
            val = int(base)
            if "/" in part:
                start, end = val, max_val
            else:
                start, end = val, val

        if start < min_val or end > max_val or start > end:
            raise ValueError(f"Value out of range [{min_val}, {max_val}]: {part}")
        values.update(range(start, end + 1, step))
    return values


def _describe_cron(fields: list[str]) -> str:
    minute, hour, dom, month, dow = fields
    parts: list[str] = []
    if minute == "*" and hour == "*":
        parts.append("Every minute")
    elif minute.startswith("*/") and hour == "*":
        parts.append(f"Every {minute[2:]} minute(s)")
    elif hour.startswith("*/"):
        parts.append(f"At minute {minute}, every {hour[2:]} hour(s)")
    elif hour == "*":
        parts.append(f"At minute {minute} of every hour")
    else:
        parts.append(f"At {hour.zfill(2)}:{minute.zfill(2)} UTC")

    if dom != "*":
        parts.append(f"on day-of-month {dom}")
    if month != "*":
        parts.append(f"in month {month}")
    if dow != "*":
        dow_names = {"0": "Sun", "1": "Mon", "2": "Tue", "3": "Wed", "4": "Thu", "5": "Fri", "6": "Sat", "7": "Sun"}
        if dow == "1-5":
            parts.append("on weekdays (Mon–Fri)")
        elif dow in ("0,6", "6,0"):
            parts.append("on weekends (Sat–Sun)")
        else:
            mapped = dow_names.get(dow, dow)
            parts.append(f"on day-of-week {mapped}")
    return " ".join(parts)


def cron_next_runs(
    expression: str,
    *,
    count: int = 5,
    start_from: datetime | None = None,
) -> dict[str, Any]:
    """Parse a standard 5-field cron expression and compute the next N UTC runs."""
    fields = expression.strip().split()
    if len(fields) != 5:
        return {
            "valid": False,
            "error": "Cron expression must have exactly 5 fields: minute hour day-of-month month day-of-week.",
        }

    try:
        minutes = _parse_cron_field(fields[0], 0, 59)
        hours = _parse_cron_field(fields[1], 0, 23)
        doms = _parse_cron_field(fields[2], 1, 31)
        months = _parse_cron_field(fields[3], 1, 12)
        dows_raw = _parse_cron_field(fields[4], 0, 7)
        # Normalize cron dow (0 or 7 = Sunday) to Python weekday (0 = Monday, 6 = Sunday)
        py_weekdays = {(d - 1) % 7 for d in dows_raw}
    except ValueError as exc:
        return {"valid": False, "error": str(exc)}

    count = max(1, min(count, 25))
    cursor = (start_from or datetime.now(timezone.utc)).replace(second=0, microsecond=0) + timedelta(minutes=1)
    runs: list[str] = []
    max_iterations = 60 * 24 * 366  # 1 year ceiling

    for _ in range(max_iterations):
        if len(runs) >= count:
            break
        if cursor.month not in months:
            # Jump to 1st of next month
            next_month = cursor.month + 1
            next_year = cursor.year + (1 if next_month > 12 else 0)
            next_month = 1 if next_month > 12 else next_month
            cursor = cursor.replace(year=next_year, month=next_month, day=1, hour=0, minute=0)
            continue
        dom_match = cursor.day in doms
        dow_match = cursor.weekday() in py_weekdays
        if fields[2] != "*" and fields[4] != "*":
            day_ok = dom_match or dow_match
        else:
            day_ok = dom_match and dow_match
        if not day_ok:
            cursor = (cursor + timedelta(days=1)).replace(hour=0, minute=0)
            continue
        if cursor.hour not in hours:
            cursor = (cursor + timedelta(hours=1)).replace(minute=0)
            continue
        if cursor.minute not in minutes:
            cursor += timedelta(minutes=1)
            continue
        runs.append(cursor.strftime("%Y-%m-%d %H:%M UTC"))
        cursor += timedelta(minutes=1)

    return {
        "valid": True,
        "expression": " ".join(fields),
        "description": _describe_cron(fields),
        "next_runs": runs,
    }


# --- 5. Encoding, Hashing & IDs ---

def encode_decode(mode: str, text: str) -> dict[str, Any]:
    """Base64 or URL encode/decode text."""
    try:
        if mode == "b64-encode":
            out = base64.b64encode(text.encode("utf-8")).decode("ascii")
        elif mode == "b64-decode":
            out = base64.b64decode(text.encode("ascii")).decode("utf-8")
        elif mode == "url-encode":
            out = urllib.parse.quote(text, safe="")
        elif mode == "url-decode":
            out = urllib.parse.unquote(text)
        else:
            return {"valid": False, "error": f"Unknown mode: {mode}"}
        return {"valid": True, "mode": mode, "output": out}
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


def compute_hashes(text: str) -> dict[str, str]:
    """Compute SHA-256, SHA-512, SHA-1, and MD5 digests for text."""
    raw = text.encode("utf-8")
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "sha512": hashlib.sha512(raw).hexdigest(),
        "sha1": hashlib.sha1(raw).hexdigest(),
        "md5": hashlib.md5(raw).hexdigest(),
    }


def generate_ids(count: int = 1, token_bytes: int = 24) -> dict[str, Any]:
    """Generate UUID v4 values and cryptographically secure hex tokens."""
    n = max(1, min(count, 50))
    return {
        "uuids": [str(uuid.uuid4()) for _ in range(n)],
        "tokens": [secrets.token_hex(max(8, min(token_bytes, 64))) for _ in range(n)],
    }


# --- 6. Text & JSON Diff ---

def unified_diff(left: str, right: str, *, left_label: str = "original", right_label: str = "modified") -> dict[str, Any]:
    """Compute a unified diff between two text blocks."""
    left_lines = left.splitlines(keepends=True)
    right_lines = right.splitlines(keepends=True)
    diff_lines = list(
        difflib.unified_diff(left_lines, right_lines, fromfile=left_label, tofile=right_label)
    )
    additions = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    deletions = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
    return {
        "identical": len(diff_lines) == 0,
        "additions": additions,
        "deletions": deletions,
        "diff": "".join(diff_lines),
    }
