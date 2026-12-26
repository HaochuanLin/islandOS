from __future__ import annotations

import unittest

from scripts.ci.pillow_advisory_guard import (
    ADVISORY_ID,
    EXPECTED_PIN,
    LOCKFILES,
    validate_temporary_exception,
)


def advisory() -> dict:
    return {
        "ghsa_id": ADVISORY_ID,
        "withdrawn_at": None,
        "vulnerabilities": [
            {
                "package": {"ecosystem": "pip", "name": "pillow"},
                "vulnerable_version_range": "<= 13.0.0",
                "first_patched_version": None,
            }
        ],
    }


def lock_texts(pin: str = EXPECTED_PIN) -> dict[str, str]:
    return {name: f"numpy==2.0\npillow=={pin}\n" for name in LOCKFILES}


class PillowAdvisoryGuardTests(unittest.TestCase):
    def test_allows_only_current_unfixed_advisory_and_exact_pins(self) -> None:
        validate_temporary_exception(advisory(), lock_texts())

    def test_fails_when_advisory_is_withdrawn(self) -> None:
        data = advisory()
        data["withdrawn_at"] = "2026-12-26T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            validate_temporary_exception(data, lock_texts())

    def test_fails_when_advisory_no_longer_covers_the_pinned_version(self) -> None:
        data = advisory()
        data["vulnerabilities"][0]["vulnerable_version_range"] = "< 13.0.0"
        with self.assertRaisesRegex(ValueError, "no longer marks"):
            validate_temporary_exception(data, lock_texts())

    def test_fails_when_fixed_version_is_published(self) -> None:
        data = advisory()
        data["vulnerabilities"][0]["first_patched_version"] = {"identifier": "13.1.0"}
        with self.assertRaisesRegex(ValueError, "fixed version"):
            validate_temporary_exception(data, lock_texts())

    def test_fails_when_lock_pin_changes_or_duplicates(self) -> None:
        with self.assertRaisesRegex(ValueError, "must contain exactly one"):
            validate_temporary_exception(advisory(), lock_texts("13.1.0"))
        duplicated = lock_texts()
        duplicated[LOCKFILES[0]] += "pillow==13.0.0\n"
        with self.assertRaisesRegex(ValueError, "must contain exactly one"):
            validate_temporary_exception(advisory(), duplicated)


if __name__ == "__main__":
    unittest.main()
