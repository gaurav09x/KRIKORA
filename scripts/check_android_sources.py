"""Static sanity checks for the Android Kotlin sources (no compiler available on this machine).

Checks: balanced braces/parens/brackets (strings and comments ignored), viewModelScope import,
declared type list, and that common component imports resolve to declared names.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "android" / "app" / "src" / "main" / "java"
BACKSLASH = chr(92)
QUOTE = chr(34)
APOS = chr(39)


def strip_kotlin(s: str) -> str:
    out: list[str] = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        if c == QUOTE:
            if s.startswith(QUOTE * 3, i):
                j = s.find(QUOTE * 3, i + 3)
                i = (j + 3) if j != -1 else n
            else:
                i += 1
                while i < n:
                    if s[i] == BACKSLASH:
                        i += 2
                        continue
                    if s[i] == QUOTE:
                        i += 1
                        break
                    i += 1
            continue
        if c == APOS:
            i += 1
            while i < n:
                if s[i] == BACKSLASH:
                    i += 2
                    continue
                if s[i] == APOS:
                    i += 1
                    break
                i += 1
            continue
        if s.startswith("//", i):
            j = s.find("\n", i)
            i = j if j != -1 else n
            continue
        if s.startswith("/*", i):
            j = s.find("*/", i + 2)
            i = (j + 2) if j != -1 else n
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main() -> int:
    files = sorted(SRC.rglob("*.kt"))
    print(f"{len(files)} kotlin files")
    issues = 0
    declared: set[str] = set()
    for f in files:
        raw = f.read_text(encoding="utf-8")
        code = strip_kotlin(raw)
        for o, c in (("{", "}"), ("(", ")"), ("[", "]")):
            if code.count(o) != code.count(c):
                print(f"UNBALANCED {o}{c} in {f.relative_to(SRC)}: {code.count(o)} vs {code.count(c)}")
                issues += 1
        if "viewModelScope" in code and "import androidx.lifecycle.viewModelScope" not in raw:
            print(f"MISSING viewModelScope import in {f.relative_to(SRC)}")
            issues += 1
        declared |= set(re.findall(r"\b(?:class|object|interface)\s+(\w+)", raw))
        declared |= set(re.findall(r"^\s*(?:private |internal )?(?:suspend )?fun\s+(?:<[^>]+>\s+)?(?:[\w.]+\??\.)?(\w+)\s*\(", raw, re.M))

    # symbols imported from com.krikora.app.* must be declared
    for f in files:
        raw = f.read_text(encoding="utf-8")
        for imp in re.findall(r"^import com\.krikora\.app\.[\w.]+\.(\w+)$", raw, re.M):
            if imp not in declared and imp[0].isupper():
                # may be a composable function (lowercase start) or property; uppercase must be a type
                print(f"UNRESOLVED import {imp} in {f.relative_to(SRC)}")
                issues += 1
    print(f"declared top-level types: {len(declared)}")
    print("RESULT:", "OK" if issues == 0 else f"{issues} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
