"""Ed t643u §5: Wind Viewer asset-budget optimization pin amendments.

The existing 80 KiB own-asset and 18 KiB CSS caps are unchanged. Each optimized
file is a lossless comment-and-trailing-whitespace reduction of the previously
pinned bytes, with a new SHA-256 pin plus an equivalence check that will fail
if any other edit is introduced.
"""
from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

# Previously pinned bytes (SHA-256 of the file at the named commit, which is
# identical across the live pin commits listed in the tests that import this).
PREVIOUS = {
    "wind-lab.js": {
        "sha256": "aca358bd4ee33fdef19da2fd6aa907f690c2b080803b11d6cb86dac99c371558",
        "pin": "8f17de6",
        "note": "Phase A public engine (Ed t497u); also matches b9dec48 / later baselines",
    },
    "wind-coast.js": {
        "sha256": "730ec70a00667dc987a4317a3be13046493223a7493003139f06ef026bed66d6",
        "pin": "b9dec48",
        "note": "Production baseline b9dec48 (identical at 8f17de6 and later frozen baselines)",
    },
    "wind.css": {
        "sha256": "e00ebe8c84521c950e4d0b29a04a5b18f70fc4f03c5c987f862b59757a6f5462",
        "pin": "b9dec48",
        "note": "Production baseline b9dec48 (identical at 21824b4 and d0b0953 frozen baselines)",
    },
}

# Filled after the files are written; test_new_pins_are_the_current_bytes keeps them honest.
NEW_SHA = {
    "wind-lab.js": "9b3d67481a278fc4088121d38f6383edc1caa2e7d8ca346b776e80dd7452a5f0",
    "wind-coast.js": "680d05d4719627f7b4effa09fed947df1e74db624af01166624a113d9634e067",
    "wind.css": "908b1f19d03ac1edfdcfed65c3ba95d2b1e66e1bae09b786e7ff106a016ce605",
}

OPTIMIZED = tuple(PREVIOUS)


def _is_ident(ch: str) -> bool:
    return ch.isalnum() or ch == "_" or ch == "$"


def _regex_context(out: list[str]) -> bool:
    """True if a '/' here would start a regular expression, not a division."""
    i = len(out) - 1
    while i >= 0 and out[i] in " \t\n\r\f\v":
        i -= 1
    if i < 0:
        return True
    ch = out[i]
    if ch in "=(,[{;:!&|?~^+-*%<>":
        return True
    # identifier / keyword
    j = i
    while j >= 0 and _is_ident(out[j]):
        j -= 1
    word = "".join(out[j + 1 : i + 1])
    return word in {
        "return", "case", "throw", "typeof", "void", "delete", "new",
        "in", "of", "await", "yield", "instanceof", "else", "do",
    }


def strip_js(src: str) -> str:
    """Remove comments and trailing whitespace; keep all tokens and strings."""
    out: list[str] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c in ("'", '"'):
            q = c
            out.append(c)
            i += 1
            while i < n:
                ch = src[i]
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if ch == q:
                    i += 1
                    break
                i += 1
            continue
        if c == "`":
            out.append(c)
            i += 1
            while i < n:
                ch = src[i]
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if ch == "`":
                    i += 1
                    break
                i += 1
            continue
        if c == "/" and nxt == "/":
            i += 2
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                i += 1
            i = min(i + 2, n)
            continue
        if c == "/" and _regex_context(out):
            out.append(c)
            i += 1
            in_class = False
            while i < n:
                ch = src[i]
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if ch == "[" and not in_class:
                    in_class = True
                elif ch == "]" and in_class:
                    in_class = False
                elif ch == "/" and not in_class:
                    i += 1
                    while i < n and src[i].isalpha():
                        out.append(src[i])
                        i += 1
                    break
                i += 1
            continue
        out.append(c)
        i += 1
    return _tidy("".join(out))


def strip_css(src: str) -> str:
    """Remove comments and trailing whitespace; keep all rules and strings."""
    out: list[str] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c in ("'", '"'):
            q = c
            out.append(c)
            i += 1
            while i < n:
                ch = src[i]
                out.append(ch)
                if ch == "\\" and i + 1 < n:
                    out.append(src[i + 1])
                    i += 2
                    continue
                if ch == q:
                    i += 1
                    break
                i += 1
            continue
        if c == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                i += 1
            i = min(i + 2, n)
            continue
        out.append(c)
        i += 1
    return _tidy("".join(out))


def _tidy(src: str) -> str:
    lines = [ln.rstrip() for ln in src.splitlines()]
    # Drop leading empty lines; collapse runs of blank lines to one.
    tidy: list[str] = []
    blank = 0
    started = False
    for ln in lines:
        if not ln:
            if not started:
                continue
            blank += 1
            if blank <= 1:
                tidy.append("")
            continue
        started = True
        blank = 0
        tidy.append(ln)
    while tidy and tidy[-1] == "":
        tidy.pop()
    return "\n".join(tidy) + "\n"


def strip_file(rel: str, src: str) -> str:
    if rel.endswith(".css"):
        return strip_css(src)
    return strip_js(src)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def previous_bytes(root: Path, rel: str, pin: str | None = None) -> bytes:
    commit = pin or PREVIOUS[rel]["pin"]
    data = subprocess.check_output(["git", "show", "%s:%s" % (commit, rel)], cwd=root)
    expected = PREVIOUS[rel]["sha256"]
    # The historical pin commit used by a particular test may be a later baseline
    # whose bytes for this file still match the recorded previous SHA. If a test
    # passes a pin whose bytes differ, the equivalence check must fail loudly.
    if sha256_bytes(data) != expected:
        raise AssertionError(
            "%s at %s is %s, not the recorded previous SHA %s"
            % (rel, commit, sha256_bytes(data), expected)
        )
    return data


def assert_equivalent(tc, root: Path, rel: str, pin: str | None = None):
    """Current file must be exactly the lossless strip of the previously pinned bytes."""
    old = previous_bytes(root, rel, pin)
    expected = strip_file(rel, old.decode()).encode()
    current = (root / rel).read_bytes()
    tc.assertEqual(current, expected, rel)
    tc.assertEqual(sha256_bytes(current), NEW_SHA[rel], rel)


# preview/wind/wind.css is kept a byte-for-byte copy of wind.css (existing guard).
