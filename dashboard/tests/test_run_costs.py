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
        self.write(progress, step=50, batch=10, examples_per_second=25, loss=0.3, peak_allocated=999999)
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual((row["stage"], row["completed"], row["total"]), ("training", 50, 200))
        self.assertEqual(row["eta_seconds"], 60)
        self.assertEqual(row["curve"], {"metric": "loss", "kind": "step", "points": [[50, 0.3]]})
        self.assertFalse(row["stale"])
        self.assertNotIn("private_vm", str(row))
        self.assertNotIn("secret", str(row))
        self.assertNotIn("peak_allocated", str(row))
        os.utime(progress, (1, 1))
        row, = run_costs.read(self.settings)["runs"]
        self.assertTrue(row["stale"])
        self.write(run / "state.json", phase="clean", exit_code=1)
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["status"], "failed")
        self.assertFalse(row["active"])
        self.assertEqual(row["curve"]["points"], [[50, 0.3]])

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

    def test_training_curve_prefers_epoch_mean_csv_and_subsamples_without_smoothing(self):
        run = self.root / "trainer"
        self.write(self.cache / "run-sources.json", alpha={"fit": str(run)})
        self.write(run / "state.json", phase="running")
        self.write(run / "mirror/probe.json", max_steps=1000, device="NVIDIA L4")
        progress = run / "mirror/progress.jsonl"
        progress.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(dict(step=i * 5, batch=8, examples_per_second=20, loss=round(2.0 / (1 + i / 20), 6)))
                 for i in range(1, 261)]
        progress.write_text("\n".join(lines) + "\n")
        # Without metrics.csv, falls back to progress.jsonl subsampled to <=200 unmodified points.
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["curve"]["kind"], "step")
        self.assertEqual(row["curve"]["metric"], "loss")
        self.assertEqual(len(row["curve"]["points"]), 200)
        self.assertEqual(row["curve"]["points"][0], [5, round(2.0 / (1 + 1 / 20), 6)])
        self.assertEqual(row["curve"]["points"][-1], [1300, round(2.0 / (1 + 260 / 20), 6)])

        # With metrics.csv present, epoch means take precedence and step-only blank rows are skipped.
        csv_path = run / "mirror/exp/run1/logs/csv/metrics.csv"
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        csv_path.write_text(
            "epoch,step,train_loss_total_step,train_loss_total_epoch\n"
            "0,49,2.9,\n"
            "0,199,,2.525\n"
            "1,399,,1.54\n"
            "2,599,,NaN\n"
            "3,799,,0.985\n"
        )
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["curve"], {
            "metric": "train_loss_total_epoch",
            "kind": "epoch_mean",
            "points": [[199, 2.525], [399, 1.54], [799, 0.985]],
        })
        self.assertNotIn("metrics.csv", json.dumps(row))

        # A symlink metrics.csv is never followed; falls back to progress.jsonl.
        real = self.root / "outside.csv"
        real.write_text("epoch,step,train_loss_total_epoch\n0,10,99.0\n")
        csv_path.unlink()
        csv_path.symlink_to(real)
        row, = run_costs.read(self.settings)["runs"]
        self.assertEqual(row["curve"]["kind"], "step")
        self.assertNotIn("99.0", json.dumps(row))

    def test_curve_record_validation_rejects_malformed_series(self):
        base = self.card.parents[1] / "runs/costs"
        valid = dict(schema="rdash-cost/1", title="Fit", date="2026-12-17",
                     status="running", source="runs/fit/receipt.md",
                     heartbeat="2026-12-17T20:00:00+00:00",
                     curve={"metric": "bce", "kind": "epoch_mean", "points": [[100, 1.2], [200, -0.1]]})
        self.write(base / "ok.json", **valid)
        self.write(base / "bad_order.json", **dict(valid, curve={"points": [[200, 1.0], [100, 0.9]]}))
        self.write(base / "bad_nan.json", **dict(valid, curve={"points": [[100, float("nan")]]}))
        self.write(base / "bad_bool.json", **dict(valid, curve={"points": [[True, 0.5]]}))
        self.write(base / "bad_kind.json", **dict(valid, curve={"kind": "ema", "points": [[10, 0.5]]}))
        self.write(base / "too_many.json", **dict(valid, curve={"points": [[i, 0.5] for i in range(201)]}))
        self.write(base / "extra_key.json", **dict(valid, curve={"points": [[10, 0.5]], "path": "/secret"}))
        view = run_costs.read(self.settings)
        self.assertEqual([r["id"] for r in view["runs"]], ["ok"])
        self.assertEqual(view["runs"][0]["curve"]["points"], [[100, 1.2], [200, -0.1]])
        self.assertEqual(len(view["warnings"]), 6)
        self.assertNotIn("/secret", json.dumps(view))
