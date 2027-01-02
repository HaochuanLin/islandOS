"""Fail closed if the temporary Pillow advisory exception is no longer valid.

Remove this guard and its narrowly scoped pip-audit ignores together with the
first reviewed upgrade to a fixed Pillow release.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pip._vendor.packaging.specifiers import InvalidSpecifier, SpecifierSet
from pip._vendor.packaging.version import InvalidVersion, Version

ADVISORY_ID = "GHSA-rr9w-vmjp-9cg9"
ADVISORY_URL = f"https://api.github.com/advisories/{ADVISORY_ID}"
EXPECTED_PIN = "13.0.0"
LOCKFILES = ("requirements-ci.lock", "requirements-runtime.lock")


def validate_temporary_exception(advisory: dict, lock_texts: dict[str, str]) -> None:
    if advisory.get("ghsa_id") != ADVISORY_ID:
        raise ValueError(f"Unexpected advisory response for {ADVISORY_ID}")
    if advisory.get("withdrawn_at"):
        raise ValueError(f"{ADVISORY_ID} was withdrawn; remove the temporary ignore")

    pillow = [
        item for item in advisory.get("vulnerabilities", [])
        if item.get("package", {}).get("ecosystem") == "pip"
        and item.get("package", {}).get("name", "").lower() == "pillow"
    ]
    if not pillow:
        raise ValueError(f"{ADVISORY_ID} no longer identifies a PyPI Pillow vulnerability")

    try:
        pinned_version = Version(EXPECTED_PIN)
        affected = any(
            pinned_version in SpecifierSet(item.get("vulnerable_version_range", ""))
            for item in pillow
        )
    except (InvalidSpecifier, InvalidVersion) as exc:
        raise ValueError(f"Cannot interpret {ADVISORY_ID} affected-version range: {exc}") from exc
    if not affected:
        raise ValueError(f"{ADVISORY_ID} no longer marks the pinned Pillow version as affected")
    if any(item.get("first_patched_version") for item in pillow):
        raise ValueError(f"{ADVISORY_ID} has a published fixed version; upgrade Pillow and remove the ignore")

    for filename in LOCKFILES:
        if filename not in lock_texts:
            raise ValueError(f"Missing lockfile content: {filename}")
        pins = re.findall(r"(?im)^pillow\s*==\s*([^\s#]+)", lock_texts[filename])
        if pins != [EXPECTED_PIN]:
            raise ValueError(
                f"{filename} must contain exactly one pillow=={EXPECTED_PIN} pin "
                "while this temporary ignore is active"
            )


def main() -> int:
    request = Request(
        ADVISORY_URL,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "IslandOS-security-guard"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            advisory = json.load(response)
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        print(f"Cannot verify temporary Pillow exception; failing closed: {exc}", file=sys.stderr)
        return 1

    try:
        lock_texts = {name: Path(name).read_text(encoding="utf-8") for name in LOCKFILES}
        validate_temporary_exception(advisory, lock_texts)
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    print(
        f"{ADVISORY_ID} remains active with no published fix; both audited "
        f"lockfiles remain pinned to Pillow {EXPECTED_PIN}. The narrow ignore is still required."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
