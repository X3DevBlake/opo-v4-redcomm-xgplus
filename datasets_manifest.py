"""
OPO Open-Licensed Datasets & RAG Provenance Gate (v1.4.0)

Zero-dependency pure-Python loader, license validator, and query catalog for
strictly open-licensed datasets, benchmarks, LoRA/distillation recipes, and
public technical standards used by Omni (rag_index.py, benchmarks_runner.py,
and rsi_runner.py).

Legal & Provenance Policy:
- Direct ingestion/bundling allowed ONLY for verified OSI / CC-BY / CC0 /
  Public Domain licenses (MIT, Apache-2.0, CC-BY-4.0, CC0, BSD, Public Domain).
- Standards with non-OSI prose redistribution terms (IETF Trust prose, 3GPP/ETSI)
  are strictly tagged `metadata_link_only` (never bulk-ingested into RAG prose).
- Proprietary weights, BSL/source-available wrappers, leaked/private datasets,
  and unlabeled sources are rejected.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ALLOWED_DIRECT_LICENSES = (
    "mit",
    "apache-2.0",
    "apache 2.0",
    "cc-by-4.0",
    "cc by 4.0",
    "cc0",
    "bsd",
    "public domain",
)

METADATA_ONLY_MARKERS = (
    "ietf trust",
    "bcp 78",
    "3gpp",
    "etsi",
)

REJECTED_LICENSE_MARKERS = (
    "bsl",
    "business source",
    "proprietary",
    "closed",
    "all rights reserved",
    "non-commercial only",
    "unknown",
    "unlicensed",
)


def classify_license(license_str: str) -> Tuple[bool, str, str]:
    """Validate a license string and return (accepted, policy, reason).

    Policies:
      - ``direct_ok``: OSI / CC-BY / CC0 / Public Domain verified for direct use.
      - ``metadata_link_only``: Public standard; metadata & canonical link only.
      - ``rejected``: Unverified, source-available (e.g. BSL), or restrictive.
    """
    raw = (license_str or "").strip()
    if not raw:
        return False, "rejected", "missing license declaration"
    lowered = raw.lower()
    for bad in REJECTED_LICENSE_MARKERS:
        if bad in lowered:
            return False, "rejected", f"disallowed license marker: {bad}"
    for meta in METADATA_ONLY_MARKERS:
        if meta in lowered:
            return True, "metadata_link_only", "non-OSI standard prose; metadata/link-only"
    for good in ALLOWED_DIRECT_LICENSES:
        if good in lowered:
            return True, "direct_ok", f"verified open license ({good})"
    return False, "rejected", f"unrecognized or non-open license: {raw}"


@dataclasses.dataclass
class DatasetEntry:
    id: str
    category: str
    name: str
    url: str
    license: str
    rag_policy: str
    approx_size: str = ""
    recommended_use: str = ""
    omni_module: str = ""
    notes: str = ""
    license_verified: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)

    def searchable_text(self) -> str:
        """Compact metadata string safe for local TF-IDF indexing (never bulk prose)."""
        parts = [
            self.id,
            self.category,
            self.name,
            self.license,
            self.rag_policy,
            self.recommended_use,
            self.omni_module,
            self.approx_size,
            self.notes,
            self.url,
        ]
        joined = " | ".join(p for p in parts if p)
        return joined + " | " + joined.replace("-", " ").replace("/", " ").replace("_", " ")


BUILTIN_VERIFIED_MANIFEST: List[Dict[str, Any]] = [
    {
        "id": "swe-bench",
        "category": "benchmark",
        "name": "SWE-bench / SWE-bench Verified",
        "url": "https://github.com/swe-bench/SWE-bench",
        "license": "MIT",
        "rag_policy": "direct_eval_ok",
        "approx_size": "500 Verified instances",
        "recommended_use": "eval",
        "omni_module": "benchmarks_runner.py",
    },
    {
        "id": "terminal-bench",
        "category": "benchmark",
        "name": "Terminal-Bench",
        "url": "https://github.com/harbor-framework/terminal-bench",
        "license": "Apache-2.0",
        "rag_policy": "direct_eval_ok",
        "approx_size": "CLI agent task suite",
        "recommended_use": "eval",
        "omni_module": "benchmarks_runner.py",
    },
    {
        "id": "mmlu-pro",
        "category": "benchmark",
        "name": "MMLU-Pro",
        "url": "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro",
        "license": "MIT",
        "rag_policy": "direct_eval_ok",
        "approx_size": "12,032 questions",
        "recommended_use": "eval",
        "omni_module": "benchmarks_runner.py",
    },
    {
        "id": "livecodebench",
        "category": "benchmark",
        "name": "LiveCodeBench",
        "url": "https://github.com/livecodebench/livecodebench",
        "license": "MIT",
        "rag_policy": "direct_eval_ok",
        "approx_size": "Rolling v1-v6 code tasks",
        "recommended_use": "eval",
        "omni_module": "benchmarks_runner.py",
    },
    {
        "id": "bfcl-v1-v3",
        "category": "benchmark",
        "name": "Berkeley Function Calling Leaderboard (BFCL)",
        "url": "https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard",
        "license": "Apache-2.0",
        "rag_policy": "direct_eval_ok",
        "approx_size": "2,000+ eval items",
        "recommended_use": "eval",
        "omni_module": "benchmarks_runner.py / functions_engine.py",
    },
    {
        "id": "axiom-math-verified",
        "category": "dataset",
        "name": "Omega-Factory/axiom-math-verified",
        "url": "https://huggingface.co/datasets/Omega-Factory/axiom-math-verified",
        "license": "Apache-2.0",
        "rag_policy": "direct_rag_and_sft_ok",
        "approx_size": "796,122 rows (96 Parquet shards)",
        "recommended_use": "rag_and_lora_sft_rlvr",
        "omni_module": "rag_index.py",
        "notes": "65 OSI repos included; 14 unlicensed excluded upstream.",
    },
    {
        "id": "internlm-lean-workbook",
        "category": "dataset",
        "name": "internlm/Lean-Workbook",
        "url": "https://huggingface.co/datasets/internlm/Lean-Workbook",
        "license": "Apache-2.0",
        "rag_policy": "direct_rag_and_eval_ok",
        "approx_size": "~57K formal-informal math pairs",
        "recommended_use": "rag_and_eval",
        "omni_module": "rag_index.py",
    },
    {
        "id": "nvidia-open-code-reasoning",
        "category": "dataset",
        "name": "nvidia/OpenCodeReasoning",
        "url": "https://huggingface.co/datasets/nvidia/OpenCodeReasoning",
        "license": "CC-BY-4.0",
        "rag_policy": "sft_with_attribution",
        "approx_size": "567,850 rows (split_0)",
        "recommended_use": "lora_sft_distillation",
        "omni_module": "rsi_runner.py",
    },
    {
        "id": "open-r1-math-220k",
        "category": "dataset",
        "name": "open-r1/OpenR1-Math-220k",
        "url": "https://huggingface.co/datasets/open-r1/OpenR1-Math-220k",
        "license": "Apache-2.0",
        "rag_policy": "direct_sft_ok",
        "approx_size": "~220K rows",
        "recommended_use": "lora_sft_distillation",
        "omni_module": "rsi_runner.py",
    },
    {
        "id": "hf-smoltalk",
        "category": "dataset",
        "name": "HuggingFaceTB/smoltalk",
        "url": "https://huggingface.co/datasets/HuggingFaceTB/smoltalk",
        "license": "Apache-2.0",
        "rag_policy": "verify_subset_terms",
        "approx_size": "2,197,730 rows (4.15 GB)",
        "recommended_use": "lora_sft",
        "notes": "Audit imported subset terms prior to commercial bundling.",
    },
    {
        "id": "nvidia-distill-lora-recipes",
        "category": "recipe",
        "name": "NVIDIA/model-distillation-finetuning-recipes",
        "url": "https://github.com/NVIDIA/model-distillation-finetuning-recipes",
        "license": "Apache-2.0",
        "rag_policy": "direct_code_ok",
        "approx_size": "Compact PyTorch FSDP2 repo",
        "recommended_use": "open_weight_lora_distillation_recipe",
        "omni_module": "omni_router.py",
    },
    {
        "id": "huggingface-trl",
        "category": "recipe",
        "name": "huggingface/trl",
        "url": "https://github.com/huggingface/trl",
        "license": "Apache-2.0",
        "rag_policy": "direct_code_ok",
        "approx_size": "Python post-training library",
        "recommended_use": "open_weight_post_training_recipe",
        "omni_module": "rsi_runner.py",
    },
    {
        "id": "nist-fips-203",
        "category": "standard",
        "name": "NIST FIPS 203 (ML-KEM)",
        "url": "https://csrc.nist.gov/pubs/fips/203/final",
        "license": "Public Domain (U.S. Gov)",
        "rag_policy": "direct_rag_ok",
        "recommended_use": "rag",
        "omni_module": "qkd_hybrid.py",
    },
    {
        "id": "nist-fips-204",
        "category": "standard",
        "name": "NIST FIPS 204 (ML-DSA)",
        "url": "https://csrc.nist.gov/pubs/fips/204/final",
        "license": "Public Domain (U.S. Gov)",
        "rag_policy": "direct_rag_ok",
        "recommended_use": "rag",
        "omni_module": "qkd_hybrid.py",
    },
    {
        "id": "nist-fips-205",
        "category": "standard",
        "name": "NIST FIPS 205 (SLH-DSA)",
        "url": "https://csrc.nist.gov/pubs/fips/205/final",
        "license": "Public Domain (U.S. Gov)",
        "rag_policy": "direct_rag_ok",
        "recommended_use": "rag",
        "omni_module": "qkd_hybrid.py",
    },
    {
        "id": "ietf-hpke-rfc9180-draft05",
        "category": "standard",
        "name": "IETF RFC 9180 / draft-ietf-hpke-hpke-05 (HPKE)",
        "url": "https://www.rfc-editor.org/info/rfc9180/",
        "license": "BCP 78 / Simplified BSD (code); IETF Trust (prose)",
        "rag_policy": "metadata_link_only_for_prose",
        "recommended_use": "rag_metadata_only",
        "omni_module": "qkd_hybrid.py",
    },
]


class DatasetCatalog:
    """Provenance-verified open dataset, benchmark, and recipe catalog."""

    def __init__(self, include_builtin: bool = True):
        self._entries: Dict[str, DatasetEntry] = {}
        self.rejected: List[Dict[str, str]] = []
        if include_builtin:
            self.ingest_records(BUILTIN_VERIFIED_MANIFEST)

    def ingest_records(self, records: Iterable[Dict[str, Any]]) -> Dict[str, int]:
        added = 0
        skipped_dup = 0
        rejected = 0
        for rec in records:
            entry_id = str(rec.get("id") or "").strip()
            name = str(rec.get("name") or entry_id).strip()
            url = str(rec.get("url") or "").strip()
            lic = str(rec.get("license") or "").strip()
            accepted, policy, reason = classify_license(lic)
            if not entry_id or not url or not accepted:
                rejected += 1
                self.rejected.append(
                    {"id": entry_id or name or "unknown", "license": lic, "reason": reason}
                )
                continue
            if entry_id in self._entries:
                skipped_dup += 1
                continue
            rag_policy = str(rec.get("rag_policy") or policy)
            if policy == "metadata_link_only" and "metadata" not in rag_policy:
                rag_policy = "metadata_link_only"
            self._entries[entry_id] = DatasetEntry(
                id=entry_id,
                category=str(rec.get("category") or "dataset"),
                name=name,
                url=url,
                license=lic,
                rag_policy=rag_policy,
                approx_size=str(rec.get("approx_size") or ""),
                recommended_use=str(rec.get("recommended_use") or ""),
                omni_module=str(rec.get("omni_module") or ""),
                notes=str(rec.get("notes") or ""),
                license_verified=True,
            )
            added += 1
        return {"added": added, "skipped_duplicates": skipped_dup, "rejected": rejected}

    def load_manifest_file(self, path: Path) -> Dict[str, int]:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        records = data.get("new_entries") or data.get("entries") or []
        return self.ingest_records(records)

    def load_from_workspace(self, workspace_root: Path) -> int:
        loaded_files = 0
        root = Path(workspace_root)
        for candidate_dir in (root / "datasets_and_rag", root):
            if not candidate_dir.is_dir():
                continue
            for manifest_path in sorted(candidate_dir.glob("*Manifest*.json")):
                try:
                    self.load_manifest_file(manifest_path)
                    loaded_files += 1
                except Exception:
                    continue
        return loaded_files

    def entries(self, category: Optional[str] = None) -> List[DatasetEntry]:
        items = list(self._entries.values())
        if category:
            cat_l = category.strip().lower()
            items = [e for e in items if e.category.lower() == cat_l]
        return items

    def search(self, query: str = "", category: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        q_terms = [t for t in query.lower().split() if t]
        scored: List[Tuple[int, DatasetEntry]] = []
        for entry in self.entries(category=category):
            hay = entry.searchable_text().lower()
            if not q_terms:
                scored.append((1, entry))
            else:
                hits = sum(1 for t in q_terms if t in hay)
                if hits > 0:
                    scored.append((hits, entry))
        scored.sort(key=lambda x: (-x[0], x[1].id))
        return [e.to_dict() for _, e in scored[: max(1, limit)]]

    def audit_summary(self) -> Dict[str, Any]:
        by_cat: Dict[str, int] = {}
        metadata_only = 0
        for e in self._entries.values():
            by_cat[e.category] = by_cat.get(e.category, 0) + 1
            if "metadata" in e.rag_policy:
                metadata_only += 1
        return {
            "total_verified": len(self._entries),
            "by_category": by_cat,
            "metadata_link_only_count": metadata_only,
            "rejected_count": len(self.rejected),
            "rejected": list(self.rejected),
            "license_policy": "OSI/CC-BY/CC0/Public-Domain-Only (non-OSI standards metadata_link_only)",
        }
