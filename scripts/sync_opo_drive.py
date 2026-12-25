#!/usr/bin/env python3
"""Daily idempotent read-only sync for OPO v4.0, New opo cad, OPO product showcase & Opo cad.

Usage:
  python3 /home/antigravity/sync_opo_drive.py           # full incremental sync
  python3 /home/antigravity/sync_opo_drive.py --dry-run # report delta only

Suggested crontab (daily at 04:30 UTC):
  30 4 * * * /usr/bin/python3 /home/antigravity/sync_opo_drive.py >> /home/antigravity/sync_history.log 2>&1
"""
import argparse
import concurrent.futures
import datetime
import json
import os
import re
import subprocess
import time
from collections import Counter
from PIL import Image

SITE_DIR = "/home/antigravity/opo-website"
SHOW_DIR = os.path.join(SITE_DIR, "assets", "showcase")
TB_DIR = os.path.join(SITE_DIR, "assets", "textbooks")
NEW_CAD_DIR = os.path.join(SITE_DIR, "assets", "new_cad_thumbs")
TMP_DIR = "/home/antigravity/.cache/opo_sync_tmp"
LOG_FILE = "/home/antigravity/sync_history.log"

ROOTS = [
    ("New opo cad", "1cgH8ZmJK7eU6OpIF0TOtRbvTFOKikdOR"),
    ("OPO product showcase", "1FYHXySyVYO4melUbOATXJxOSKFk_Uf1V"),
    ("OPO v4.0 Master", "1fUopuxHmErbOmVaTthEKkglVm7z9tPaR"),
    ("Opo cad", "1kXEuSl5azoznswPt-IeTtFkXkr368X_2"),
]

for d in (SHOW_DIR, TB_DIR, NEW_CAD_DIR, TMP_DIR):
    os.makedirs(d, exist_ok=True)


def gdrive_json(args):
    for attempt in range(4):
        p = subprocess.run(["gdrive", "readonly"] + args + ["--json"], capture_output=True, text=True)
        if p.returncode == 0:
            try:
                return json.loads(p.stdout)
            except Exception:
                return None
        if "rateLimit" in (p.stderr or "") or "403" in (p.stderr or "") or "429" in (p.stderr or ""):
            time.sleep(2.5 * (attempt + 1))
        else:
            break
    return None


def download_file(fid, out_path):
    if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
        return True
    for attempt in range(4):
        p = subprocess.run(["gdrive", "readonly", "download", fid, "--out", out_path], capture_output=True, text=True)
        if p.returncode == 0 and os.path.exists(out_path) and os.path.getsize(out_path) > 100:
            return True
        if "rateLimit" in (p.stderr or "") or "403" in (p.stderr or "") or "429" in (p.stderr or ""):
            time.sleep(2.5 * (attempt + 1))
        else:
            time.sleep(0.5)
    return False


def scan_root(label, root_id):
    seen_folders = set()
    queue = [(root_id, label)]
    files = []
    folders = 0
    while queue:
        wave = [(fid, path) for fid, path in queue if fid not in seen_folders]
        if not wave:
            break
        for fid, _ in wave:
            seen_folders.add(fid)
        next_q = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            futs = {ex.submit(gdrive_json, ["ls", fid]): (fid, path) for fid, path in wave}
            for fut in concurrent.futures.as_completed(futs):
                fid, path = futs[fut]
                data = fut.result()
                items = data if isinstance(data, list) else (data.get("files", data.get("items", [])) if isinstance(data, dict) else [])
                for it in items:
                    mime = it.get("mimeType", "")
                    if mime == "application/vnd.google-apps.folder":
                        folders += 1
                        next_q.append((it.get("id", ""), f"{path}/{it.get('name', '')}"))
                    else:
                        files.append({
                            "id": it.get("id", ""),
                            "name": it.get("name", ""),
                            "mimeType": mime,
                            "size": int(it.get("size", 0) or 0),
                            "modifiedTime": it.get("modifiedTime", ""),
                            "folder": path.split("/")[-1],
                            "root": label,
                        })
        queue = next_q
    return files, folders


def classify_textbook(filename):
    n = filename.upper()
    if re.search(r"OPO[-_]K[-_]|KINDERGARTEN", n):
        level = "Kindergarten"
    elif re.search(r"OPO[-_]G1[_-]|OPO[-_]G2[_-]|GR1|GR2|G12|G1_2", n):
        level = "Grades 1–2"
    elif re.search(r"OPO[-_]G3[_-]|OPO[-_]G4[_-]|OPO[-_]G5[_-]|K5", n):
        level = "Grades 3–5 & K–5"
    elif re.search(r"OPO[-_]G6[_-]|OPO[-_]G7[_-]|OPO[-_]G8[_-]|OPO[-_]MS\d|OPO[-_]MS68|MIDDLE", n):
        level = "Middle School (6–8)"
    elif re.search(r"OPO[-_]G9[_-]|OPO[-_]G10[_-]|OPO[-_]G11[_-]|OPO[-_]G12[_-]|OPO[-_]HS|HIGH_SCHOOL", n):
        level = "High School / DE"
    elif re.search(r"OPO[-_]AS\d*[_-]|OPO[-_]BS\d*[_-]|COLLEGE|UNDERGRAD", n):
        level = "AS / BS College"
    elif re.search(r"OPO[-_]MS[_-]|MASTER", n):
        level = "Master's (MS)"
    elif re.search(r"OPO[-_]PHD|DOCTORAL", n):
        level = "Doctoral (PhD)"
    else:
        level = "Reference Sample"

    if "INSTRUCTORS_EDITION" in n or "TEACHERS_EDITION" in n or "TEACHER_EDITION" in n:
        edition = "Teacher's Edition"
    elif "FULLY_ILLUSTRATED" in n:
        edition = "Fully Illustrated"
    elif "STUDENT_EDITION" in n or "_STUDENT_" in n:
        edition = "Student Edition"
    else:
        edition = "McGraw-Style Ch."
    return level, edition


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"[{ts}] Starting OPO Drive sync (dry_run={args.dry_run})")

    seen = {}
    folder_counts = {}
    for label, rid in ROOTS:
        flist, fcnt = scan_root(label, rid)
        folder_counts[label] = fcnt
        for fi in flist:
            fid = fi.get("id")
            if fid and fid not in seen:
                seen[fid] = fi
        print(f"  Scanned {label}: {fcnt} folders, {len(flist)} files")

    all_files = list(seen.values())
    idx_path = os.path.join(SITE_DIR, "full_drive_index.json")
    prev_total = 0
    if os.path.exists(idx_path):
        try:
            prev_total = json.load(open(idx_path)).get("stats", {}).get("totalFiles", 0)
        except Exception:
            pass

    tb_new = {}
    for f in all_files:
        if f["folder"] == "06_McGrawStyle_Textbooks_and_Lab_Sandboxes" and f["name"].lower().endswith(".pdf"):
            cur = tb_new.get(f["name"])
            if not cur or f["modifiedTime"] > cur["modifiedTime"]:
                tb_new[f["name"]] = f

    print(f"  Unique files: {len(all_files)} (previous: {prev_total}, delta: {len(all_files) - prev_total:+d})")
    print(f"  Textbooks found: {len(tb_new)}")

    if args.dry_run:
        print("Dry run complete — no local files modified.")
        return

    # Sync any missing textbook PDFs
    tb_list = []
    for f in sorted(tb_new.values(), key=lambda x: x["name"]):
        safe_fn = re.sub(r"[^A-Za-z0-9._-]", "_", f["name"])
        out_p = os.path.join(TB_DIR, safe_fn)
        if download_file(f["id"], out_p):
            sz = os.path.getsize(out_p)
            lvl, ed = classify_textbook(f["name"])
            tb_list.append({
                "id": f["id"],
                "title": f["name"].replace(".pdf", "").replace("_", " ").strip(),
                "file": safe_fn,
                "local": f"assets/textbooks/{safe_fn}",
                "level": lvl,
                "edition": ed,
                "sizeLabel": f"{sz / 1e6:.2f} MB" if sz >= 1e6 else f"{max(1, sz // 1024)} KB",
                "driveUrl": f"https://drive.google.com/file/d/{f['id']}/view",
            })
    json.dump(tb_list, open(os.path.join(SITE_DIR, "textbooks_manifest.json"), "w"), indent=2)

    # Rebuild full_drive_index.json
    images, glbs, videos = [], [], []
    counts = Counter()
    for fi in all_files:
        name = fi["name"]
        nl = name.lower()
        kb = max(1, fi["size"] // 1024) if fi["size"] else 0
        if fi["mimeType"] == "application/vnd.google-apps.document":
            counts["gdocs"] += 1
        elif fi["mimeType"] == "application/vnd.google-apps.spreadsheet":
            counts["gsheets"] += 1
        if nl.endswith((".png", ".jpg", ".jpeg", ".webp")):
            counts["images"] += 1
            images.append([fi["id"], name, fi["folder"], fi["root"], kb])
        elif nl.endswith(".svg"):
            counts["svgs"] += 1
        elif nl.endswith(".glb"):
            counts["glbs"] += 1
            glbs.append([fi["id"], name, fi["folder"], kb])
        elif nl.endswith(".mp4"):
            counts["mp4s"] += 1
            videos.append([fi["id"], name, fi["folder"], fi["root"], kb])
        elif nl.endswith(".pdf"):
            counts["pdfs"] += 1
        elif nl.endswith(".wav"):
            counts["wavs"] += 1
        elif nl.endswith(".pptx"):
            counts["pptx"] += 1
        elif nl.endswith(".dxf"):
            counts["dxf"] += 1
        elif nl.endswith(".step"):
            counts["step"] += 1
        elif nl.endswith(".stl"):
            counts["stl"] += 1

    images.sort(key=lambda r: (r[3], r[2], r[1]))
    glbs.sort(key=lambda r: r[1])
    videos.sort(key=lambda r: (r[3], r[1]))

    stats = {
        "totalFiles": len(all_files),
        "images": counts["images"],
        "svgs": counts["svgs"],
        "glbs": counts["glbs"],
        "mp4s": counts["mp4s"],
        "pdfs": counts["pdfs"],
        "textbooks": len(tb_list),
        "gdocs": counts["gdocs"],
        "gsheets": counts["gsheets"],
        "pptx": counts["pptx"],
        "wavs": counts["wavs"],
        "dxf": counts["dxf"],
        "step": counts["step"],
        "stl": counts["stl"],
        "updatedAt": ts[:10],
    }
    json.dump({"stats": stats, "images": images, "glbs": glbs, "videos": videos}, open(idx_path, "w"), separators=(",", ":"))
    with open(LOG_FILE, "a") as lf:
        lf.write(f"[{ts}] synced total={len(all_files)} images={counts['images']} glbs={counts['glbs']} videos={counts['mp4s']} textbooks={len(tb_list)}\n")
    print("Sync complete:", json.dumps(stats))


if __name__ == "__main__":
    main()
