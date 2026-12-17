import json
from dataclasses import replace
from unittest.mock import patch

from fixtures import RepoTest
from dashboard.app import run_costs


class Costs(RepoTest):
    def write(self, path, **data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))

    @patch("dashboard.app.inspection.cached")
    @patch("dashboard.app.inspection.json_lines")
    def test_queue_joins_cards_and_receipts_once_and_flags_host_outage(self, recent, cached):
        config = replace(self.settings, ssh_hosts=("pool", "offline"))
        with self.card.open("a") as stream:
            stream.write('\n```probe-status\n{"host":"pool","jobs":[41,42]}\n```\n')
        self.write(self.card.parents[1] / "runs/pool-41.json", schema="rdash-receipt/1",
                   host="pool", job=41, project="alpha", via="attach", card="question.md",
                   step="infer", argv=["private"])
        recent.side_effect = [[dict(job="41", state="RUNNING", workdir="/hidden"),
                               dict(job="43_1", state="PENDING", workdir="/projects/beta/tmp")], None]
        cached.return_value = {41: dict(reduced="RUNNING", tasks={"41": dict(elapsed="3:15")}),
                               42: dict(reduced="COMPLETED"), 43: dict(reduced="PENDING")}
        view = run_costs.read(config)
        self.assertNotIn("private", json.dumps(view))
        self.assertNotIn("hidden", json.dumps(view))
        records = {row["id"]: row for row in view["runs"]}
        self.assertEqual(len(view["runs"]), 2)
        self.assertEqual(records["pool-41"]["project"], "alpha")
        self.assertEqual(records["pool-41"]["elapsed"], "3:15")
        self.assertEqual(records["pool-43"]["status"], "queued")
        self.assertEqual(records["pool-43"]["project"], "beta")
        self.assertIn("offline", " ".join(view["warnings"]))

    def test_progress_is_from_the_worker_and_ages_without_new_work(self):
        import os
        run = self.root / "allocated"
        self.write(self.cache / "run-sources.json", alpha={"trial": str(run)})
        self.write(run / "state.json", phase="running", vm_id="private_vm", published={"secret": "x"})
        self.write(run / "mirror/probe.json", max_steps=200, device="L4")
        progress = run / "mirror/progress.jsonl"
        self.write(progress, step=50, batch=10, examples_per_second=25, loss=0.3)
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual((row["stage"], row["completed"], row["total"]), ("training", 50, 200))
        self.assertEqual(row["eta_seconds"], 60)
        self.assertFalse(row["stale"])
        self.assertNotIn("private_vm", str(row))
        self.assertNotIn("loss", str(row))
        os.utime(progress, (1, 1))
        row, = run_costs.read(self.settings)["runs"]
        self.assertTrue(row["stale"])
        self.write(run / "state.json", phase="clean", exit_code=1)
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["status"], "failed")
        self.assertFalse(row["active"])

    def test_controller_status_and_cache_do_not_create_invented_charges(self):
        root = self.root / "worker"
        self.write(self.cache / "run-sources.json", beta={"demo": str(root)})
        self.write(root / "reports/cost.json", schema="rdash-cost/1", status="running", date="2026-11-10",
                   title="Demo", source="receipt", estimated={"inference": "reused", "decoding": 0.36})
        self.write(root / "control/state.json", run_state="active", budget={"reserved_seconds": 600},
                   tasks={"infer/train": {"state": "committed"}, "decode/train": {"active_attempt": "a1"}})
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["stage"], "decoding")
        self.assertEqual(row["estimated"], {"inference": "reused", "decoding": 0.36})
        self.assertEqual(row["billed"], {})
        self.assertNotIn("reserved_seconds", str(row))

    def test_bad_files_and_stale_snapshots_cannot_replace_completed_receipts(self):
        draft = dict(schema="rdash-cost/1", title="Run", date="2026-12-01",
                     status="completed", source="log.md", estimated={"training": 5.14})
        base = self.card.parents[1] / "runs/costs"
        self.write(base / "final.json", **draft)
        self.write(self.cache / "run-costs/alpha/final.json", **dict(draft, status="running"))
        self.write(base / "nan.json", **dict(draft, estimated={"decoding": float("nan")}))
        self.write(base / "bool.json", **dict(draft, estimated={"inference": True}))
        self.write(base / "bad.json", **dict(draft, source="https://domain.test/?signed=private"))
        (base / "leak.json").symlink_to(base / "final.json")
        self.write(self.cache / "run-costs/beta/final.json", **dict(draft, status="allocated"))
        view = run_costs.read(self.settings)
        entries = {r["project"]: r for r in view["runs"]}
        self.assertEqual(entries["alpha"]["status"], "completed")
        self.assertTrue(entries["beta"]["stale"])
        self.assertEqual(len(view["runs"]), 2)
        self.assertEqual(len(view["warnings"]), 4)
        self.assertNotIn("private", json.dumps(view))

    def test_unavailable_mirror_does_not_hide_the_ledger_or_disclose_paths(self):
        self.write(self.cache / "run-sources.json", beta={"demo": "/private/absent-folder"})
        self.write(self.cache / "run-costs/beta/demo.json", schema="rdash-cost/1", title="Demo",
                   date="2026-11-05", source="invoice.md", status="running", estimated={"training": 0})
        view = run_costs.read(self.settings)
        row, = view["runs"]
        self.assertEqual(row["estimated"], {"training": 0})
        self.assertTrue(row["stale"])
        self.assertTrue(view["warnings"])
        self.assertNotIn("/private", json.dumps(view))

    def test_mismatched_run_identity_never_contributes_progress(self):
        run = self.root / "wrong"
        self.write(self.cache / "run-sources.json", alpha={"trial": str(run)})
        self.write(run / "control/state.json", run_id="another", run_state="active", tasks={})
        view = run_costs.read(self.settings)
        self.assertEqual(view["runs"], [])
        self.assertEqual(len(view["warnings"]), 1)

    def test_offline_queue_does_not_erase_project_costs(self):
        config = replace(self.settings, ssh_hosts=("pool",))
        self.write(self.card.parents[1] / "runs/costs/trial.json", schema="rdash-cost/1",
                   date="2026-12-01", title="Trial", source="receipt", status="completed")
        with patch("dashboard.app.receipts.launch_roots", side_effect=ValueError("unavailable")):
            view = run_costs.read(config)
        self.assertEqual(len(view["runs"]), 1)
        self.assertIn("scheduler", " ".join(view["warnings"]))
