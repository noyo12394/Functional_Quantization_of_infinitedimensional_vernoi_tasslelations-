import json

import numpy as np

from fq.algorithms.base import FQAlgorithm
from fq.provenance import THREAD_ENV_VARS, build_run_metadata, environment_snapshot, write_run_metadata
from fq.runner import run_algorithm


class RecordingAlgorithm(FQAlgorithm):
    name = "RECORDING"

    def __init__(self):
        super().__init__(n_quanta=1, max_iter=1, tol=1e-4)
        self.seen_seeds = []

    def step(self, Xr, seed):
        self.seen_seeds.append(seed)
        center = Xr.mean(axis=0, keepdims=True)
        sse = float(np.sum((Xr - center) ** 2))
        return {"time": 0.0, "sse": sse, "iter": 1, "centers": center}


def test_run_algorithm_records_and_uses_seed_start(tmp_path):
    algorithm = RecordingAlgorithm()
    X = np.arange(24, dtype=float).reshape(4, 6)
    payload = run_algorithm(
        algorithm,
        [6, 3],
        X,
        n_exp=3,
        seed_start=7,
        results_dir=tmp_path,
        verbose_every=0,
    )
    assert payload["experiment_seeds"] == [7, 8, 9]
    assert algorithm.seen_seeds == [7, 8, 9, 7, 8, 9]


def test_environment_snapshot_reports_thread_policy(monkeypatch):
    for variable in THREAD_ENV_VARS:
        monkeypatch.setenv(variable, "1")
    snapshot = environment_snapshot()
    assert snapshot["threading"]["policy"] == "single_thread_requested_for_all_known_libraries"
    assert "all_loaded_threadpools_single_threaded" in snapshot["threading"]
    assert "cpu_model" in snapshot["hardware"]
    assert snapshot["hardware"]["logical_cores"]
    assert snapshot["python"]["version"]


def test_run_metadata_is_machine_readable(tmp_path):
    metadata = build_run_metadata(
        "unit_test_replacement",
        config={"methods": ["LX"], "n_experiments": 2},
        seeds={"data_seed": 11, "experiment_seeds": [20, 21]},
    )
    path = write_run_metadata(tmp_path / "run_metadata.json", metadata)
    loaded = json.loads(path.read_text())
    assert loaded["schema_version"] == 1
    assert loaded["artifact_class"] == "replacement_run"
    assert loaded["historical_paper_values_reproduced"] is False
    assert loaded["seeds"]["experiment_seeds"] == [20, 21]
    assert loaded["environment"]["threading"]["policy"]
