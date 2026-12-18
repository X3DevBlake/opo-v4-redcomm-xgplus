"""
Automated offline tests for OPO v1.4.0:
- Open-dataset provenance gate & license classification (`datasets_manifest.py`)
- RAG verified-dataset metadata ingestion (`rag_index.py`)
- OPO-CORE-01 SDK & live localhost HTTP/JSON daemon (`opo_core_service.py`)
- CLI (`opo datasets`, `opo core`, `/datasets`, `/core`) & Tools/Functions wiring
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
import urllib.request
from pathlib import Path

from datasets_manifest import DatasetCatalog, classify_license
from opo_cli import OpoCliShell, VERSION, main
from opo_core_service import OpoCoreSDK, OpoCoreService
from rag_index import LocalRagIndex


class TestV14DatasetsAndCoreService(unittest.TestCase):
    def test_version_bumped_to_1_4_0(self):
        self.assertEqual(VERSION, "1.4.0")

    def test_license_classifier_accepts_tags_and_rejects(self):
        ok, pol, _ = classify_license("Apache-2.0")
        self.assertTrue(ok)
        self.assertEqual(pol, "direct_ok")

        ok_cc, pol_cc, _ = classify_license("CC-BY-4.0")
        self.assertTrue(ok_cc)
        self.assertEqual(pol_cc, "direct_ok")

        ok_ietf, pol_ietf, _ = classify_license("BCP 78 / Simplified BSD (code); IETF Trust (prose)")
        self.assertTrue(ok_ietf)
        self.assertEqual(pol_ietf, "metadata_link_only")

        ok_bsl, pol_bsl, _ = classify_license("Business Source License 1.1 (BSL)")
        self.assertFalse(ok_bsl)
        self.assertEqual(pol_bsl, "rejected")

        ok_prop, pol_prop, _ = classify_license("Proprietary")
        self.assertFalse(ok_prop)
        self.assertEqual(pol_prop, "rejected")

    def test_catalog_loads_workspace_manifest_and_rejects_unlicensed(self):
        with tempfile.TemporaryDirectory() as tmp:
            ds_dir = Path(tmp) / "datasets_and_rag"
            ds_dir.mkdir(parents=True, exist_ok=True)
            manifest = {
                "manifest_version": "0.2.0",
                "new_entries": [
                    {
                        "id": "custom-open-mit",
                        "category": "dataset",
                        "name": "Custom Open MIT Dataset",
                        "url": "https://example.org/custom-mit",
                        "license": "MIT",
                    },
                    {
                        "id": "blocked-bsl-wrapper",
                        "category": "benchmark",
                        "name": "Blocked BSL Wrapper",
                        "url": "https://example.org/bsl",
                        "license": "BSL 1.1",
                    },
                ],
            }
            (ds_dir / "OPO_Open_Datasets_and_RAG_Manifest_v0.2.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            cat = DatasetCatalog(include_builtin=True)
            loaded = cat.load_from_workspace(Path(tmp))
            self.assertEqual(loaded, 1)
            ids = {e.id for e in cat.entries()}
            self.assertIn("custom-open-mit", ids)
            self.assertNotIn("blocked-bsl-wrapper", ids)
            audit = cat.audit_summary()
            self.assertGreaterEqual(audit["total_verified"], 17)
            self.assertEqual(audit["rejected_count"], 1)

    def test_rag_ingests_verified_datasets_metadata(self):
        cat = DatasetCatalog(include_builtin=True)
        rag = LocalRagIndex()
        added = rag.ingest_verified_datasets(cat)
        self.assertGreaterEqual(added, 16)
        hits = rag.search("axiom lean4 apache", top_k=3)
        self.assertTrue(any("axiom-math-verified" in str(h["path"]) for h in hits))

    def test_opo_core_sdk_and_localhost_http_daemon(self):
        sdk = OpoCoreSDK(workspace_root=Path(__file__).resolve().parent)
        health = sdk.health()
        self.assertEqual(health["service"], "opo-core-01")
        self.assertEqual(health["version"], "1.4.0")
        self.assertEqual(health["status"], "healthy")

        svc = OpoCoreService(sdk=sdk, host="127.0.0.1", port=0)
        base_url = svc.start()
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                h_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(h_data["status"], "healthy")

            with urllib.request.urlopen(f"{base_url}/telemetry", timeout=8) as resp:
                self.assertEqual(resp.status, 200)
                t_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(t_data["redcomm_failover"]["within_50ms_budget"])
                self.assertTrue(t_data["qkd_hybrid"]["ok"])
                self.assertTrue(t_data["bft_quorum"]["ok"])
                self.assertTrue(t_data["optical_kvcache"]["ok"])

            with urllib.request.urlopen(f"{base_url}/datasets?category=benchmark", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                d_data = json.loads(resp.read().decode("utf-8"))
                self.assertGreaterEqual(len(d_data["items"]), 5)

            with urllib.request.urlopen(f"{base_url}/benchmarks", timeout=8) as resp:
                self.assertEqual(resp.status, 200)
                b_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(b_data["run_mode"], "offline_smoke")
                self.assertTrue(b_data["ok"])
                self.assertGreaterEqual(b_data["suites_run"], 5)
        finally:
            svc.stop()

    def test_cli_and_tools_datasets_and_core_wiring(self):
        buf = io.StringIO()
        shell = OpoCliShell(persist_history=False, json_mode=True, stdout=buf)
        shell.execute_line("/datasets audit")
        audit_out = json.loads(buf.getvalue())
        self.assertTrue(audit_out["ok"])
        self.assertGreaterEqual(audit_out["total_verified"], 16)

        buf2 = io.StringIO()
        shell2 = OpoCliShell(persist_history=False, json_mode=True, stdout=buf2)
        shell2.execute_line("/core health")
        core_out = json.loads(buf2.getvalue())
        self.assertTrue(core_out["ok"])
        self.assertEqual(core_out["service"], "opo-core-01")

        # ToolsEngine direct execution
        res = shell.tools.execute("search_datasets", {"query": "bfcl", "category": "benchmark"})
        self.assertTrue(res["ok"])
        self.assertTrue(any(it["id"] == "bfcl-v1-v3" for it in res["items"]))

        # One-shot CLI main() smoke
        with contextlib.redirect_stdout(io.StringIO()):
            rc = main(["--no-persist-history", "--json", "datasets"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
