#!/usr/bin/env python3
"""Generate a deterministic 100K-sector batch render queue & archetype manifest from Drive CSV."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sector_xlsx_parser as sxp


def build_batch_queue(csv_path: Path, out_json: Path) -> dict:
    rows = sxp.read_rollup_sectors(csv_path)
    domains = []
    archetype_counts: dict[str, int] = {}
    total_target = 0
    total_completed = 0
    for r in rows:
        spec = sxp.spec_from_rollup_row(r)
        arch = spec["archetype"]
        archetype_counts[arch] = archetype_counts.get(arch, 0) + 1
        tgt = int(r["total_target"].replace(",", ""))
        done = int(r["completed"].replace(",", ""))
        total_target += tgt
        total_completed += done
        domains.append({
            "sector_id": r["sector_id"],
            "macro_domain": r["macro_domain"],
            "tier": r["tier"],
            "completed": done,
            "target": tgt,
            "remaining": tgt - done,
            "archetype": arch,
            "sample_dimensions_mm": spec["dimensions_mm"],
            "recommended_render_mode": (
                "full_12_12_1_cycles" if "Tier A" in r["tier"]
                else "hero_bp01_exp01_plus_lazy_svg"
            ),
        })

    out = {
        "source_csv": csv_path.name,
        "macro_domain_count": len(domains),
        "total_completed_sectors": total_completed,
        "total_target_sectors": total_target,
        "total_remaining_sectors": total_target - total_completed,
        "archetype_distribution_across_domains": archetype_counts,
        "domains": domains,
    }
    out_json.write_text(json.dumps(out, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    csv_in = Path(sys.argv[1])
    out_p = Path(sys.argv[2])
    q = build_batch_queue(csv_in, out_p)
    print(f"Wrote {out_p} ({q['macro_domain_count']} domains, {q['total_target_sectors']:,} target sectors, {q['archetype_distribution_across_domains']})")
