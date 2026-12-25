"""SPDX open-license allowlist validator for OPO/Omni model fine-tuning."""

from __future__ import annotations

from typing import FrozenSet

ALLOWED_LICENSES: FrozenSet[str] = frozenset(
    {
        "apache-2.0",
        "mit",
        "bsd-2-clause",
        "bsd-3-clause",
        "mpl-2.0",
        "cc-by-4.0",
        "cc-by-sa-4.0",
        "gemma",
        "gemma-terms",
        "llama-3.1-community",
        "llama-3.2-community",
        "qwen-research",
    }
)


def normalize_license(label: str) -> str:
    return (label or "").strip().lower().replace("_", "-")


def require_allowed_license(label: str, *, subject: str = "model") -> str:
    """Validate that a base model/dataset license is on the OPO allowlist."""
    norm = normalize_license(label)
    if not norm:
        raise ValueError(f"License label is required for {subject!r}.")
    if norm not in ALLOWED_LICENSES:
        allowed = ", ".join(sorted(ALLOWED_LICENSES))
        raise ValueError(
            f"Disallowed or unrecognized license {label!r} for {subject!r}. "
            f"Allowed values: {allowed}"
        )
    return norm
