#!/usr/bin/env python3
"""OPO 5M v5+ Cinema Resumable Rolling-Shard Factory Coordinator.

Reads media/universe_5m/sectors_5m.db in STRICT priority order:
  1. Phase A: S01-S25 (100,000 OPO Hardware rows FIRST)
  2. Phase B: W01-W32 (2,400,000 World / Infra / Flora / Arch / FX rows)
  3. Phase C: X01-X32 (2,500,000 Megastructures / Rail / Ship / Robotics / Cosmos rows)

Rolling shard lifecycle per shard:
  SQLite page -> 4 parallel persistent Blender 4.0 workers -> SHA-256 uniqueness audit ->
  ZIP archive -> disk guard -> gdrive mutate upload to 11_5M_Blender_V5P_Shards ->
  verify Drive file ID -> delete local shard files -> atomically update checkpoint_5m_v5p.json.

Resume any time with:
  python3 scripts/world_5m/factory_v5p_5m.py --shards-this-run 4 --shard-size 2500 --workers 4
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
DB_PATH = REPO / "media" / "universe_5m" / "sectors_5m.db"
WORKER = REPO / "scripts" / "world_5m" / "worker_v5p_5m.py"
STATE_DIR = REPO / "media" / "universe_5m_v5p"
CKPT_PATH = STATE_DIR / "checkpoint_5m_v5p.json"
DEFAULT_DRIVE_FOLDER = os.environ.get("OPO_V5P_DRIVE_FOLDER_ID", "")  # 11_5M_Blender_V5P_Shards

SELECT_COLS = (
    "sector_id, family_id, category, archetype, product_name, materials, "
    "condition_tag, width, depth, height, unit, config_tag, standard_code, "
    "surface_finish, dna_hash"
)


def _free_gb(path: Path) -> float:
    st = os.statvfs(path)
    return (st.f_bavail * st.f_frsize) / (1024 ** 3)


def _load_ckpt() -> dict:
    if CKPT_PATH.exists():
        return json.loads(CKPT_PATH.read_text(encoding="utf-8"))
    return {
        "schema": "opo-5m-v5p-shard-checkpoint/v1",
        "drive_folder_id": DEFAULT_DRIVE_FOLDER,
        "total_target": 5_000_000,
        "completed_assets": 0,
        "next_shard_index": 1,
        "phase_cursor": {"S": 0, "W": 0, "X": 0},
        "phase_keyset": {},
        "shards": [],
        "updated_utc": datetime.now(timezone.utc).isoformat(),
    }


def _save_ckpt(ckpt: dict):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ckpt["updated_utc"] = datetime.now(timezone.utc).isoformat()
    tmp = CKPT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(ckpt, indent=2), encoding="utf-8")
    tmp.replace(CKPT_PATH)


def _fetch_next_batch(conn: sqlite3.Connection, ckpt: dict, shard_size: int):
    """Fetches rows strictly ordered S (100K) -> W (2.4M) -> X (2.5M) using keyset pagination."""
    rows = []
    phase_used = []
    cur = dict(ckpt["phase_cursor"])
    keyset = dict(ckpt.get("phase_keyset") or {})
    keys = [k.strip() for k in SELECT_COLS.split(",")]
    for phase, prefix, cap in (("S", "S%", 100_000), ("W", "W%", 2_400_000), ("X", "X%", 2_500_000)):
        if len(rows) >= shard_size:
            break
        if cur[phase] >= cap:
            continue
        need = shard_size - len(rows)
        last_k = keyset.get(phase)
        if last_k:
            got = conn.execute(
                f"SELECT {SELECT_COLS} FROM sectors "
                "WHERE family_id LIKE ? AND (family_id > ? OR (family_id = ? AND sector_id > ?)) "
                "ORDER BY family_id, sector_id LIMIT ?",
                (prefix, last_k[0], last_k[0], last_k[1], need),
            ).fetchall()
        else:
            got = conn.execute(
                f"SELECT {SELECT_COLS} FROM sectors WHERE family_id LIKE ? "
                "ORDER BY family_id, sector_id LIMIT ? OFFSET ?",
                (prefix, need, cur[phase]),
            ).fetchall()
        if not got:
            cur[phase] = cap
            continue
        batch = [dict(zip(keys, g)) for g in got]
        rows.extend(batch)
        cur[phase] += len(batch)
        keyset[phase] = [batch[-1]["family_id"], batch[-1]["sector_id"]]
        phase_used.append(f"{phase}({len(batch)})")
    return rows, cur, keyset, "+".join(phase_used)


def _run_worker(idx: int, chunk_path: Path, out_dir: Path, res_path: Path):
    cmd = [
        "blender", "--background", "--python-exit-code", "1",
        "--python", str(WORKER), "--",
        "--chunk", str(chunk_path),
        "--out-dir", str(out_dir),
        "--result", str(res_path),
    ]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"Worker {idx} failed (rc={p.returncode}): {p.stderr[-800:] or p.stdout[-800:]}")
    return json.loads(res_path.read_text(encoding="utf-8"))


def _upload_drive(zip_path: Path, parent_id: str, max_attempts: int = 5) -> str:
    last_err = ""
    for attempt in range(1, max_attempts + 1):
        p = subprocess.run(
            ["gdrive", "mutate", "upload", str(zip_path), "--parent", parent_id, "--json"],
            capture_output=True, text=True,
        )
        txt = (p.stdout or "").strip()
        err = (p.stderr or "").strip()
        if p.returncode == 0:
            try:
                obj = json.loads(txt)
                for k in ("id", "file_id", "fileId"):
                    if k in obj and obj[k]:
                        return str(obj[k])
                if isinstance(obj.get("data"), dict) and obj["data"].get("id"):
                    return str(obj["data"]["id"])
            except Exception:
                pass
            m = re.search(r'"id"\s*:\s*"([^"]+)"', txt) or re.search(r"\b([A-Za-z0-9_-]{25,})\b", txt)
            if m:
                return m.group(1)
            last_err = f"Could not parse Drive ID from: {txt[:300]}"
        else:
            last_err = err or txt
            if "rateLimitExceeded" in last_err or "Quota exceeded" in last_err or "503" in last_err or "500" in last_err:
                wait_s = min(90, 12 * (2 ** (attempt - 1)))
                print(f"[DRIVE] Rate limit / transient error (attempt {attempt}/{max_attempts}), backing off {wait_s}s...", flush=True)
                time.sleep(wait_s)
                continue
        raise RuntimeError(f"gdrive upload failed: {last_err}")
    raise RuntimeError(f"gdrive upload failed after {max_attempts} attempts: {last_err}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard-size", type=int, default=2500)
    ap.add_argument("--shards-this-run", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--drive-folder", default=DEFAULT_DRIVE_FOLDER)
    ap.add_argument("--min-free-gb", type=float, default=5.0)
    ap.add_argument("--max-runtime-s", type=float, default=300.0)
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--keep-local", action="store_true")
    args = ap.parse_args()

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    ckpt = _load_ckpt()
    ckpt["drive_folder_id"] = args.drive_folder
    conn = sqlite3.connect(str(DB_PATH))

    fetch_state = {
        "phase_cursor": dict(ckpt["phase_cursor"]),
        "phase_keyset": dict(ckpt.get("phase_keyset") or {}),
    }
    next_idx = ckpt["next_shard_index"]
    pending = None

    def _upload_and_time(zp: Path, folder: str):
        t_u = time.perf_counter()
        fid = _upload_drive(zp, folder, max_attempts=8)
        return fid, time.perf_counter() - t_u

    def _commit(pend):
        fut, zp, meta, f_cur, f_ks = pend
        drive_id, up_s = fut.result()
        if not args.keep_local and not args.no_upload and zp.exists():
            zp.unlink()
        ckpt["phase_cursor"] = f_cur
        ckpt["phase_keyset"] = f_ks
        ckpt["completed_assets"] += meta["count"]
        ckpt["next_shard_index"] = meta["shard_index"] + 1
        meta["upload_s"] = round(up_s, 2)
        meta["drive_file_id"] = drive_id
        meta["completed_utc"] = datetime.now(timezone.utc).isoformat()
        ckpt["shards"].append(meta)
        _save_ckpt(ckpt)
        print(
            f"[SHARD {meta['shard_index']:04d}] DONE! {meta['count']} unique={meta['unique_sha256']}/{meta['count']} | "
            f"{meta['first_sector_id']}..{meta['last_sector_id']} | {meta['zip_mb']:.1f} MB (avg {meta['avg_kb']:.1f} KB) | "
            f"build {meta['build_s']:.1f}s ({meta['assets_per_s']}/s) + zip {meta['zip_s']:.1f}s + up {up_s:.1f}s | "
            f"Drive={drive_id} | total={ckpt['completed_assets']:,}/5,000,000",
            flush=True,
        )

    run_t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as up_ex:
        for s_loop in range(args.shards_this_run):
            if s_loop > 0 and args.max_runtime_s > 0 and (time.monotonic() - run_t0) >= args.max_runtime_s:
                print(f"[GUARD] Runtime budget reached ({time.monotonic() - run_t0:.0f}s >= {args.max_runtime_s:.0f}s). Draining pending upload cleanly.", flush=True)
                break
            free_gb = _free_gb(STATE_DIR)
            if free_gb < args.min_free_gb:
                print(f"[GUARD] Low disk ({free_gb:.1f} GB < {args.min_free_gb:.1f} GB). Stopping cleanly.", flush=True)
                break

            rows, next_cur, next_keyset, phase_tag = _fetch_next_batch(conn, fetch_state, args.shard_size)
            if not rows:
                print("[FACTORY] All 5,000,000 sectors complete!", flush=True)
                break

            shard_idx = next_idx
            next_idx += 1
            fetch_state["phase_cursor"] = next_cur
            fetch_state["phase_keyset"] = next_keyset

            phase_code = phase_tag.split("(")[0].replace("+", "_")
            shard_name = f"OPO_5M_V5P_SHARD_{shard_idx:04d}_{phase_code}"
            work_dir = STATE_DIR / "tmp_work" / shard_name
            blends_dir = work_dir / "blend"
            chunks_dir = work_dir / "chunks"
            if work_dir.exists():
                shutil.rmtree(work_dir)
            blends_dir.mkdir(parents=True, exist_ok=True)
            chunks_dir.mkdir(parents=True, exist_ok=True)

            t0 = time.perf_counter()
            nw = max(1, min(args.workers, len(rows)))
            chunk_paths = []
            for wi in range(nw):
                sub = rows[wi::nw]
                cp = chunks_dir / f"chunk_{wi}.json"
                rp = chunks_dir / f"res_{wi}.json"
                cp.write_text(json.dumps(sub), encoding="utf-8")
                chunk_paths.append((wi, cp, rp))

            print(f"[SHARD {shard_idx:04d}] Building {len(rows)} assets ({phase_tag}) across {nw} turbo Blender workers...", flush=True)
            items = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=nw) as ex:
                futs = [ex.submit(_run_worker, wi, cp, blends_dir, rp) for wi, cp, rp in chunk_paths]
                for f in concurrent.futures.as_completed(futs):
                    res = f.result()
                    items.extend(res["items"])

            build_s = time.perf_counter() - t0
            items.sort(key=lambda x: x["sector_id"])
            uniq_shas = len({x["sha256_16"] for x in items})
            if uniq_shas != len(items):
                raise RuntimeError(f"SHA-256 uniqueness failed in {shard_name}: {uniq_shas}/{len(items)}")
            raw_mb = sum(x["bytes"] for x in items) / (1024 * 1024)
            avg_kb = (raw_mb * 1024) / max(1, len(items))
            fams = sorted({x["family_id"] for x in items})
            first_sid, last_sid = items[0]["sector_id"], items[-1]["sector_id"]

            manifest = {
                "shard_name": shard_name,
                "shard_index": shard_idx,
                "phase": phase_tag,
                "count": len(items),
                "unique_sha256": uniq_shas,
                "families": fams,
                "first_sector_id": first_sid,
                "last_sector_id": last_sid,
                "raw_mb": round(raw_mb, 2),
                "avg_kb": round(avg_kb, 1),
                "build_s": round(build_s, 2),
                "assets_per_s": round(len(items) / max(0.01, build_s), 2),
                "shared_lib_ref": "OPO_5M_SHARED_LIB_V5P",
                "items": items,
            }
            man_p = work_dir / f"{shard_name}_manifest.json"
            man_p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            zip_path = STATE_DIR / f"{shard_name}.zip"
            t_zip = time.perf_counter()
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
                zf.write(man_p, arcname=man_p.name)
                for bp in sorted(blends_dir.glob("*.blend")):
                    zf.write(bp, arcname=f"blend/{bp.name}")
            zip_mb = zip_path.stat().st_size / (1024 * 1024)
            zip_s = time.perf_counter() - t_zip

            if not args.keep_local:
                shutil.rmtree(work_dir, ignore_errors=True)

            # Drain previous upload strictly in order before enqueueing this shard
            if pending is not None:
                _commit(pending)
                pending = None

            meta = {
                "shard_index": shard_idx,
                "shard_name": shard_name,
                "phase": phase_tag,
                "count": len(items),
                "unique_sha256": uniq_shas,
                "first_sector_id": first_sid,
                "last_sector_id": last_sid,
                "families": f"{fams[0]}..{fams[-1]} ({len(fams)})",
                "zip_mb": round(zip_mb, 2),
                "avg_kb": round(avg_kb, 1),
                "build_s": round(build_s, 2),
                "zip_s": round(zip_s, 2),
                "assets_per_s": round(len(items) / max(0.01, build_s), 2),
            }
            if args.no_upload:
                fut = up_ex.submit(lambda: ("LOCAL_ONLY", 0.0))
            else:
                fut = up_ex.submit(_upload_and_time, zip_path, args.drive_folder)
            pending = (fut, zip_path, meta, dict(next_cur), dict(next_keyset))

        if pending is not None:
            _commit(pending)

    conn.close()


if __name__ == "__main__":
    main()
