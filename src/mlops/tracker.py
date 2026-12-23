import json
from datetime import datetime, timezone
from pathlib import Path
import yaml


class ExperimentTracker:
    def __init__(self, run_name: str, runs_dir: str = "experiments/runs"):
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.run_id = f"{ts}_{run_name}"
        self.run_dir = Path(runs_dir) / self.run_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.predictions_file = self.run_dir / "predictions.jsonl"

    def log_configs(self, rag_cfg_path: str, agent_cfg_path: str, manifest_path: str) -> None:
        snapshot = {
            "run_id": self.run_id,
            "rag_config": yaml.safe_load(Path(rag_cfg_path).read_text(encoding="utf-8")),
            "agent_config": yaml.safe_load(Path(agent_cfg_path).read_text(encoding="utf-8")),
            "corpus_manifest": json.loads(Path(manifest_path).read_text(encoding="utf-8")),
        }
        (self.run_dir / "config_snapshot.yaml").write_text(
            yaml.safe_dump(snapshot, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    def log_trace(self, record: dict) -> None:
        with self.predictions_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def log_metrics(self, metrics: dict) -> None:
        (self.run_dir / "metrics_report.json").write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )