from pathlib import Path
import argparse

from fq.algorithms import ALGORITHMS
from fq.data import synthesize_paper_data
from fq.provenance import build_run_metadata, utc_now_iso, write_run_metadata
from fq.runner import build_master_df, run_algorithm


def main():
    parser = argparse.ArgumentParser(description="Run the FQ clustering benchmark.")
    parser.add_argument("--n_exp", type=int, default=5)
    parser.add_argument("--nsim", type=int, default=300)
    parser.add_argument("--n-quanta", type=int, default=20)
    parser.add_argument("--max-iter", type=int, default=10)
    parser.add_argument("--tol", type=float, default=1e-4)
    parser.add_argument("--data-seed", type=int, default=0)
    parser.add_argument("--seed-start", type=int, default=0)
    parser.add_argument("--R", type=int, nargs="+", default=[128, 256, 512])
    parser.add_argument("--methods", nargs="+", default=["LX", "LK", "KN", "MB"])
    parser.add_argument("--results", default="results/runtime")
    args = parser.parse_args()
    results_dir = Path(args.results)
    results_dir.mkdir(parents=True, exist_ok=True)
    metadata_path = results_dir / "run_metadata.json"
    experiment_seeds = [args.seed_start + exp for exp in range(args.n_exp)]
    metadata = build_run_metadata(
        run_kind="benchmark_replacement",
        config={
            "n_experiments": args.n_exp,
            "n_simulations": args.nsim,
            "n_quanta": args.n_quanta,
            "max_iterations": args.max_iter,
            "tolerance": args.tol,
            "resolutions": args.R,
            "methods": args.methods,
            "input_data": "synthetic_paper_fallback",
        },
        seeds={
            "data_seed": args.data_seed,
            "experiment_seed_start": args.seed_start,
            "experiment_seeds": experiment_seeds,
            "policy": "The same consecutive experiment seeds are paired across methods and resolutions.",
        },
    )
    write_run_metadata(metadata_path, metadata)

    try:
        X = synthesize_paper_data(nsim=args.nsim, R=max(args.R), seed=args.data_seed)
        results = {}
        for name in args.methods:
            cls = ALGORITHMS[name]
            alg = cls(n_quanta=args.n_quanta, max_iter=args.max_iter, tol=args.tol)
            results[name] = run_algorithm(
                alg,
                args.R,
                X,
                n_exp=args.n_exp,
                seed_start=args.seed_start,
                results_dir=results_dir,
                verbose_every=0,
            )
        out = results_dir / "master_summary.csv"
        build_master_df(results).to_csv(out, index=False)
    except BaseException as exc:
        metadata["status"] = "failed"
        metadata["completed_at_utc"] = utc_now_iso()
        metadata["error"] = {"type": type(exc).__name__, "message": str(exc)}
        write_run_metadata(metadata_path, metadata)
        raise
    else:
        metadata["status"] = "completed"
        metadata["completed_at_utc"] = utc_now_iso()
        metadata["artifacts"] = [
            str(out.resolve()),
            *[str((results_dir / f"{name}_results.pkl").resolve()) for name in args.methods],
        ]
        metadata["statistics"] = {
            "timing_center": "arithmetic_mean",
            "timing_dispersion": "sample_standard_deviation_ddof_1",
        }
        write_run_metadata(metadata_path, metadata)
        print(out)


if __name__ == "__main__":
    main()
