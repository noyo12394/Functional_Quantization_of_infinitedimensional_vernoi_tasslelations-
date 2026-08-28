import argparse
from pathlib import Path

import numpy as np

from applications.seismic_hazard.fq_idcvt import fq_idcvt
from fq.provenance import build_run_metadata, utc_now_iso, write_run_metadata


def main():
    parser = argparse.ArgumentParser(description="Run seismic FQ-IDCVT quantizers.")
    parser.add_argument("--N", type=int, nargs="+", default=[50, 200])
    parser.add_argument("--max_iter", type=int, default=20)
    parser.add_argument("--tol", type=float, default=1e-4)
    parser.add_argument("--nsim-factor", type=int, default=100)
    parser.add_argument("--npsim-factor", type=int, default=1000)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--out", default="results/runtime/seismic")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    metadata_path = out / "run_metadata.json"
    seeds = {str(N): args.seed_base + N for N in args.N}
    metadata = build_run_metadata(
        run_kind="seismic_quantizer_replacement",
        config={
            "quantizer_sizes": args.N,
            "max_iterations": args.max_iter,
            "tolerance": args.tol,
            "training_samples_per_quantum": args.nsim_factor,
            "weight_samples_per_quantum": args.npsim_factor,
            "scope": "FQ-IDCVT quantizer generation only; no Table 7 comparison or MCS error analysis",
        },
        seeds={
            "seed_base": args.seed_base,
            "seed_by_quantizer_size": seeds,
            "policy": "seed = seed_base + N",
        },
    )
    write_run_metadata(metadata_path, metadata)

    summaries = []
    try:
        for N in args.N:
            q, w, info = fq_idcvt(
                N,
                np.random.default_rng(seeds[str(N)]),
                max_iter=args.max_iter,
                tol=args.tol,
                nsim_factor=args.nsim_factor,
                npsim_factor=args.npsim_factor,
                verbose=True,
            )
            artifact = out / f"fq_idcvt_N{N}.npz"
            np.savez_compressed(
                artifact,
                quanta=q,
                weights=w,
                distortions=np.asarray(info["distortions"]),
            )
            summaries.append({
                "N": N,
                "seed": seeds[str(N)],
                "n_iterations": info["n_iter"],
                "final_distortion": info["final_distortion"],
                "elapsed_seconds": info["elapsed"],
                "artifact": str(artifact.resolve()),
            })
            print(f"N={N}: {info}")
    except BaseException as exc:
        metadata["status"] = "failed"
        metadata["completed_at_utc"] = utc_now_iso()
        metadata["error"] = {"type": type(exc).__name__, "message": str(exc)}
        metadata["partial_results"] = summaries
        write_run_metadata(metadata_path, metadata)
        raise
    else:
        metadata["status"] = "completed"
        metadata["completed_at_utc"] = utc_now_iso()
        metadata["artifacts"] = [summary["artifact"] for summary in summaries]
        metadata["results"] = summaries
        write_run_metadata(metadata_path, metadata)


if __name__ == "__main__":
    main()
