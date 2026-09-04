.PHONY: setup test smoke sample benchmark seismic revision-light revision-seismic revision-memory paper clean

setup:
	pip install -e ".[dev]"

test:
	pytest tests/ -q

smoke:
	jupyter nbconvert --to script notebooks/01_algorithm_benchmark.ipynb
	jupyter nbconvert --to script notebooks/02_seismic_hazard.ipynb

sample:
	python scripts/make_sample_gallery.py

benchmark:
	python scripts/run_benchmark.py --n_exp 100 --nsim 3000 --n-quanta 50 --max-iter 20 --tol 1e-4 --data-seed 0 --seed-start 0 --R 128 256 512 1024 2048 4096 8192 16384 --methods LX LE LK HT KN KM EM/GMM ANN-FQ RP-ANN-FQ KD-ANN-FQ MB HK MR-FQ Ultra-Fast CE-LE CE-MB SVD-CE-LE RP-CE-LE --results results/runtime/benchmark_full

seismic:
	python scripts/run_seismic.py --N 50 200 --max_iter 150 --tol 1e-4 --nsim-factor 100 --npsim-factor 1000 --seed-base 42 --out results/runtime/seismic_full

revision-light:
	python revision/scripts/run_revision_analyses.py --targets fidelity scaling

revision-seismic:
	OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 python revision/scripts/run_revision_analyses.py --targets seismic

revision-memory:
	python revision/scripts/profile_memory.py

paper:
	cd paper && tectonic --keep-logs --reruns 2 main.tex

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	find . -type d -name ".ipynb_checkpoints" -prune -exec rm -rf {} +
