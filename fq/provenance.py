"""Machine-readable provenance for replacement benchmark runs."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional


SCHEMA_VERSION = 1
THREAD_ENV_VARS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "BLIS_NUM_THREADS",
)
TRACKED_PACKAGES = (
    "fq-random-fields",
    "numpy",
    "scipy",
    "pandas",
    "scikit-learn",
    "matplotlib",
    "psutil",
    "threadpoolctl",
)


def utc_now_iso() -> str:
    """Return an RFC 3339 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _package_versions(packages: Iterable[str] = TRACKED_PACKAGES) -> Dict[str, Optional[str]]:
    versions: Dict[str, Optional[str]] = {}
    for package in packages:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    return versions


def _git_snapshot() -> Dict[str, Any]:
    """Read local revision details without requiring Git to be available."""

    def run_git(*args: str) -> Optional[str]:
        try:
            completed = subprocess.run(
                ["git", *args],
                check=True,
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (FileNotFoundError, subprocess.SubprocessError):
            return None
        return completed.stdout.strip()

    revision = run_git("rev-parse", "HEAD")
    branch = run_git("rev-parse", "--abbrev-ref", "HEAD")
    tracked_status = run_git("status", "--porcelain=v1", "--untracked-files=no")
    return {
        "revision": revision,
        "branch": branch,
        "tracked_worktree_dirty": None if tracked_status is None else bool(tracked_status),
    }


def _threadpool_snapshot() -> list:
    try:
        from threadpoolctl import threadpool_info
    except ImportError:
        return []
    return threadpool_info()


def _cpu_model() -> Optional[str]:
    commands = []
    if sys.platform == "darwin":
        commands = [
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            ["sysctl", "-n", "hw.model"],
        ]
    elif sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except (OSError, IndexError):
            pass

    model = platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER")

    for command in commands:
        try:
            completed = subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=2,
            )
        except (FileNotFoundError, subprocess.SubprocessError):
            continue
        if completed.stdout.strip():
            return completed.stdout.strip()
    return model or None


def environment_snapshot() -> Dict[str, Any]:
    """Capture hardware, software, and threading state relevant to timings."""
    try:
        import psutil

        physical_cores = psutil.cpu_count(logical=False)
        logical_cores = psutil.cpu_count(logical=True) or os.cpu_count()
        ram_bytes = int(psutil.virtual_memory().total)
    except ImportError:
        physical_cores = None
        logical_cores = os.cpu_count()
        ram_bytes = None

    thread_env = {name: os.environ.get(name) for name in THREAD_ENV_VARS}
    specified = {name: value for name, value in thread_env.items() if value is not None}
    if not specified:
        thread_policy = "library_default_not_explicitly_disabled"
    elif len(specified) == len(THREAD_ENV_VARS) and all(value == "1" for value in specified.values()):
        thread_policy = "single_thread_requested_for_all_known_libraries"
    else:
        thread_policy = "custom_or_partially_specified"

    loaded_threadpools = _threadpool_snapshot()
    active_pool_counts = [
        pool.get("num_threads")
        for pool in loaded_threadpools
        if isinstance(pool.get("num_threads"), int)
    ]
    uname = platform.uname()
    return {
        "captured_at_utc": utc_now_iso(),
        "platform": {
            "system": uname.system,
            "release": uname.release,
            "version": uname.version,
            "machine": uname.machine,
            "processor": uname.processor or platform.processor(),
        },
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
        },
        "hardware": {
            "cpu_model": _cpu_model(),
            "physical_cores": physical_cores,
            "logical_cores": logical_cores,
            "ram_bytes": ram_bytes,
        },
        "packages": _package_versions(),
        "threading": {
            "policy": thread_policy,
            "environment_variables": thread_env,
            "loaded_threadpools": loaded_threadpools,
            "all_loaded_threadpools_single_threaded": (
                None if not active_pool_counts else all(count == 1 for count in active_pool_counts)
            ),
        },
        "git": _git_snapshot(),
    }


def build_run_metadata(
    run_kind: str,
    config: Mapping[str, Any],
    seeds: Mapping[str, Any],
) -> Dict[str, Any]:
    """Build the initial metadata record for a new replacement run."""
    return {
        "schema_version": SCHEMA_VERSION,
        "run_kind": run_kind,
        "artifact_class": "replacement_run",
        "historical_paper_values_reproduced": False,
        "notice": (
            "This record describes a new run. The original paper timing machine, "
            "seed archive, and raw Tables 2, 5, and 7 artifacts were not retained."
        ),
        "status": "running",
        "started_at_utc": utc_now_iso(),
        "completed_at_utc": None,
        "command_argv": list(sys.argv),
        "working_directory": str(Path.cwd().resolve()),
        "config": dict(config),
        "seeds": dict(seeds),
        "environment": environment_snapshot(),
        "artifacts": [],
        "error": None,
    }


def write_run_metadata(path: Path, payload: Mapping[str, Any]) -> Path:
    """Atomically write a JSON provenance record."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n")
    temporary.replace(path)
    return path
