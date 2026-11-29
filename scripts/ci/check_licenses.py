"""Audit licenses for locked runtime dependencies.

The script exports the locked runtime dependency profile, then asks
``pip-licenses`` to inspect only those installed packages. Development-only
    tools do not change the licenses users receive with Titanspan.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from typing import cast

from packaging.requirements import InvalidRequirement, Requirement

PINNED_REQUIREMENT_LINE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^;\s\\]+)"
)
ALLOWED_LICENSES = {
    "Apache-2.0",
    "Apache Software License",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "MIT",
    "MIT AND PSF-2.0",
    "MIT License",
    "MIT-0",
    "ISC License (ISCL)",
    "Python Software Foundation License",
    "Mozilla Public License 2.0 (MPL 2.0)",
    "PSF-2.0",
}

# Review compound and reciprocal terms for the distributions that use them.
PACKAGE_LICENSES = {
    "aiohttp": "Apache-2.0 AND MIT",
    "cryptography": "Apache-2.0 OR BSD-3-Clause",
    "numpy": "BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0",
    "orjson": "MPL-2.0 AND (Apache-2.0 OR MIT)",
    "ormsgpack": "Apache-2.0 OR MIT",
    "packaging": "Apache-2.0 OR BSD-2-Clause",
    "psycopg": "LGPL-3.0-only",
    "psycopg-binary": "LGPL-3.0-only",
    "psycopg-pool": "LGPL-3.0-only",
    "regex": "Apache-2.0 AND CNRI-Python",
    "sniffio": "Apache Software License; MIT License",
    "structlog": "MIT OR Apache-2.0",
}

# These locked wheels supply an MIT license file in lieu of clean metadata.
MIT_WHEEL_LICENSES = {
    ("taskiq-dependencies", "1.5.7"): (
        "b666e365f319ac88939220e3dd894a1c8219e7b1f1dc8286b1a3657b12e4e11a"
    ),
    ("tiktoken", "0.14.0"): (
        "d197968207e832a8f1b761d4cebec572643eac83fb2c5be70d04b4c76a875753"
    ),
}

__all__ = [
    "ALLOWED_LICENSES",
    "main",
    "parse_exported_requirements",
    "validate_license_inventory",
]


def _normalize_package_name(name: str) -> str:
    """Normalize a distribution name as defined by Python packaging rules.

    Args:
        name: Distribution name from a lock export or license report.

    Returns:
        Lowercase canonical form with runs of separators replaced by ``-``.
    """
    return re.sub(r"[\s._-]+", "-", name).strip("-").lower()


def parse_exported_requirements(requirements: str) -> set[str]:
    """Extract pinned distribution names from a locked uv export.

    Args:
        requirements: Requirements-format output from ``uv export``.

    Returns:
        Canonical package names, excluding comments and hash continuation
        lines.
    """
    packages: set[str] = set()
    for line in requirements.splitlines():
        normalized_line = line.strip().removesuffix("\\")
        match = PINNED_REQUIREMENT_LINE.match(normalized_line)
        if match is None:
            continue
        try:
            requirement = Requirement(normalized_line)
        except InvalidRequirement:
            continue
        if requirement.marker is not None and not requirement.marker.evaluate():
            continue
        packages.add(_normalize_package_name(match.group(1)))
    return packages


def _string_mapping(value: object) -> dict[str, object] | None:
    """Narrow an untrusted JSON object to a string-keyed mapping.

    Args:
        value: Parsed license-report item.

    Returns:
        Valid string-keyed object or ``None`` for malformed data.
    """
    if not isinstance(value, dict):
        return None
    raw_mapping = cast("dict[object, object]", value)
    if not all(isinstance(key, str) for key in raw_mapping):
        return None
    return cast("dict[str, object]", raw_mapping)


def _reported_license(
    record: dict[str, object],
    package: str,
    license_name: str,
) -> str:
    """Accept verified wheel license text when metadata is insufficient.

    Args:
        record: Report fields for one locked distribution.
        package: Normalized distribution name.
        license_name: License from distribution metadata.

    Returns:
        The verified MIT identifier or the original license value.
    """
    license_text = record.get("LicenseText")
    version = record.get("Version")
    if not isinstance(version, str) or not isinstance(license_text, str):
        return license_name.strip()
    if license_name.strip() in {"UNKNOWN", license_text.strip()}:
        digest = hashlib.sha256(license_text.strip().encode()).hexdigest()
        if MIT_WHEEL_LICENSES.get((package, version)) == digest:
            return "MIT"
    return license_name.strip()


def _license_diagnostic(package: str, license_name: str) -> str | None:
    """Report missing or unreviewed license metadata.

    Args:
        package: Normalized distribution name.
        license_name: License value to verify.

    Returns:
        Policy failure message, if any.
    """
    if not license_name or license_name.casefold() in {
        "unknown",
        "unknown license",
        "unlicensed",
    }:
        return f"unknown license metadata for {package}"
    if (
        license_name not in ALLOWED_LICENSES
        and PACKAGE_LICENSES.get(package) != license_name
    ):
        return f"unreviewed license for {package}: {license_name}"
    return None


def validate_license_inventory(
    payload: str,
    *,
    expected_packages: set[str],
) -> tuple[list[tuple[str, str]], list[str]]:
    """Compare reported runtime licenses with locked packages and policy.

    Args:
        payload: JSON output from ``pip-licenses --format=json``.
        expected_packages: Canonical runtime package names from uv export.

    Returns:
        Sorted package/license rows and policy diagnostics.
    """
    try:
        parsed: object = json.loads(payload)
    except json.JSONDecodeError as exc:
        reason = f"license report contains invalid JSON: {exc}"
        return [], [reason]
    if not isinstance(parsed, list):
        return [], ["license report must be a JSON list"]

    records = cast("list[object]", parsed)
    observed: dict[str, str] = {}
    errors: list[str] = []
    for record in records:
        mapping = _string_mapping(record)
        name = mapping.get("Name") if mapping else None
        license_name = mapping.get("License") if mapping else None
        if (
            mapping is None
            or not isinstance(name, str)
            or not isinstance(license_name, str)
        ):
            errors.append("license report contains an invalid package record")
            continue
        normalized = _normalize_package_name(name)
        if normalized in observed:
            errors.append(f"duplicate package license record: {normalized}")
        observed[normalized] = _reported_license(
            mapping,
            normalized,
            license_name,
        )

    rows: list[tuple[str, str]] = []
    errors.extend(
        f"missing package license metadata: {package}"
        for package in sorted(expected_packages - set(observed))
    )
    errors.extend(
        f"unexpected package in runtime license report: {package}"
        for package in sorted(set(observed) - expected_packages)
    )

    for package, license_name in sorted(observed.items()):
        reason = _license_diagnostic(package, license_name)
        if reason is not None:
            errors.append(reason)
        if reason is None or reason.startswith("unreviewed license"):
            rows.append((package, license_name))

    return sorted(rows), errors


def _run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a fixed local verification command and preserve its diagnostics.

    Args:
        command: Argument vector without shell interpretation.

    Returns:
        Captured standard output and error streams.
    """
    # The executable and arguments come from PATH and fixed project policy;
    # shell parsing is deliberately disabled for both subprocesses.
    return subprocess.run(  # noqa: S603
        command,
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )


def main() -> int:
    """Audit locked runtime dependencies and emit a license inventory.

    Return a nonzero process status when dependency metadata is incomplete,
    a license is unreviewed, or a required tool fails.
    """
    uv = shutil.which("uv")
    pip_licenses = shutil.which("pip-licenses")
    if uv is None or pip_licenses is None:
        sys.stderr.write("ERROR: uv and pip-licenses must be installed.\n")
        return 1

    export = _run_command(
        [
            uv,
            "export",
            "--locked",
            "--no-dev",
            "--extra",
            "ai",
            "--no-emit-project",
            "--format",
            "requirements.txt",
        ]
    )
    if export.returncode != 0:
        sys.stderr.write(export.stderr)
        return export.returncode
    packages = parse_exported_requirements(export.stdout)
    if not packages:
        sys.stderr.write("ERROR: locked runtime dependency profile is empty.\n")
        return 1

    report = _run_command(
        [
            pip_licenses,
            "--python",
            sys.executable,
            "--from=mixed",
            "--with-license-file",
            "--format=json",
            "--packages",
            *sorted(packages),
        ]
    )
    if report.returncode != 0:
        sys.stderr.write(report.stderr)
        return report.returncode

    rows, errors = validate_license_inventory(
        report.stdout,
        expected_packages=packages,
    )
    for name, license_name in rows:
        sys.stdout.write(f"{name}: {license_name}\n")
    for error in errors:
        sys.stderr.write(f"ERROR: {error}\n")
    if errors:
        return 1

    sys.stdout.write(f"Audited {len(rows)} locked runtime dependencies.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
