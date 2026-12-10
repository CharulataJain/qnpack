"""
run_rate_sweep.py
-----------------
Sweep EPR generation rate directly via magic_state_delay_ns = 1e9 / rate_hz.

Runs Grover4 2QPU, QAOA 9q 2QPU, Plaquette 1d_2qpu, Plaquette 2d_2qpu
across 8 rate values (derived from initpl=0..0.7 with 1G retry timing).
All other params held at Full SotA (coll=0.69, coup=0.9, det=True,
photon_loss=0.2, T1=600ms, T2=60ms).  Bell pairs delivered with F=1
(magic mode); decoherence comes entirely from T1/T2 during the delay.

Usage (from qnpack repo root):
    python -m qnpack.dqc.experiments.run_rate_sweep
    python -m qnpack.dqc.experiments.run_rate_sweep --smoke
"""

import argparse
import csv
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import yaml

HERE     = Path(__file__).resolve().parent
DQC_DIR  = HERE.parent
REPO_ROOT = DQC_DIR.parent.parent

# ── Rate values (Hz) and corresponding delays (ns) ───────────────────────────
RATES_HZ = [4233, 3429, 2709, 2074, 1524, 1058, 677, 381]

# ── Circuit definitions ───────────────────────────────────────────────────────
CIRCUITS = [
    {
        "key":          "grover4_2qpu",
        "label":        "Grover4 2QPU",
        "mode":         "cisco",
        "qasm":         "qasm/grover4_2qpu.qasm",
        "num_qpu":      2,
        "metric":       "p_target",
        "target":       "1011",
        "output_dir":   "results/rate_sweep/grover4_2qpu",
        "baseline":     str(HERE / "grover_bsm_ket_initpl_baseline.yml"),
    },
    {
        "key":          "qaoa9_2qpu",
        "label":        "QAOA 9q 2QPU",
        "mode":         "tket",
        "dist_commands": "commands/qaoa_9_2qpu.txt",
        "measure_qubits": "{1: [20, 21, 22, 23, 24, 25], 3: [20, 21, 22]}",
        "num_qpu":      2,
        "metric":       "p_top",
        "output_dir":   "results/rate_sweep/qaoa9_2qpu",
        "baseline":     str(DQC_DIR / "parameters.yml"),
    },
    {
        "key":          "plaquette_1d_2qpu",
        "label":        "Plaquette 1d 2QPU",
        "mode":         "cisco_v2",
        "qasm":         "qasm/plaquette_sweep/9qubit_2qpu_plaq121_obc_L9_g1.000_dt0.1000_n6.qasm",
        "num_qpu":      2,
        "metric":       "p_center",
        "center_col":   "meas_4",
        "output_dir":   "results/rate_sweep/plaquette_1d_2qpu",
        "baseline":     str(HERE / "plaquette_baseline.yml"),
    },
    {
        "key":          "plaquette_2d_2qpu",
        "label":        "Plaquette 2d 2QPU",
        "mode":         "cisco_v2",
        "qasm":         "qasm/plaquette_sweep/9qubit_2qpu_plaq2d121_obc_Lx3_Ly3_g1.000_dt0.1000_n6.qasm",
        "num_qpu":      2,
        "metric":       "p_center",
        "center_col":   "meas_4",
        "output_dir":   "results/rate_sweep/plaquette_2d_2qpu",
        "baseline":     str(HERE / "plaquette_baseline.yml"),
    },
]

NUM_RUNS = 500


def _build_config(circ, rate_hz, num_runs):
    delay_ns = round(1e9 / rate_hz)
    with open(circ["baseline"]) as f:
        cfg = yaml.safe_load(f)

    cfg["sim"]["iterations"] = num_runs
    cfg["sim"]["max_workers"] = "auto"
    cfg["sim"]["formalism"]   = "KET"
    cfg["entanglement"]["method"]               = "magic"
    cfg["entanglement"]["magic_state_delay_ns"] = delay_ns
    cfg["qpu"]["num_qpu_nodes"] = circ["num_qpu"]

    cfg["circuit"]["mode"] = circ["mode"]
    if circ["mode"] == "tket":
        cfg["circuit"]["dist_commands_file"] = str(DQC_DIR / circ["dist_commands"])
        cfg["circuit"]["measure_qubits"]     = circ["measure_qubits"]
    else:
        cfg["circuit"]["qasm_file"] = str(DQC_DIR / circ["qasm"])

    return cfg


def _metric(rows, circ):
    if circ["metric"] == "p_target":
        tgt = circ["target"]
        counts = Counter(r.get("bitstring", "").strip() for r in rows)
        return counts.get(tgt, 0) / len(rows) if rows else 0.0
    elif circ["metric"] == "p_top":
        counts = Counter(r.get("bitstring", "").strip() for r in rows if r.get("bitstring", "").strip())
        return counts.most_common(1)[0][1] / len(rows) if counts else 0.0
    elif circ["metric"] == "p_center":
        col = circ["center_col"]
        vals = [int(r[col]) for r in rows if r.get(col, "").strip()]
        return sum(vals) / len(vals) if vals else float("nan")
    raise ValueError(f"Unknown metric: {circ['metric']}")


def run_condition(circ, rate_hz, num_runs, smoke=False):
    delay_ns = round(1e9 / rate_hz)
    out_dir  = DQC_DIR / circ["output_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)

    tag      = f"{circ['key']}_rate{rate_hz}hz_{num_runs}runs"
    if smoke:
        tag += "_smoke"
    raw_path = out_dir / f"{tag}.csv"
    cfg_path = out_dir / f"{tag}.yml"
    log_path = out_dir / f"{tag}.log"

    if raw_path.exists():
        print(f"  RESUME {tag}", flush=True)
    else:
        cfg = _build_config(circ, rate_hz, num_runs if not smoke else 2)
        cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False))

        staging = out_dir / f"{tag}_staging"
        staging.mkdir(exist_ok=True)
        cmd = [sys.executable, "-m", "qnpack.dqc.sim",
               "-p", str(cfg_path), "-b", str(DQC_DIR),
               "-o", str(staging), "-n", str(num_runs if not smoke else 2)]
        env = os.environ.copy()
        for v in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS",
                  "VECLIB_MAXIMUM_THREADS","NUMEXPR_NUM_THREADS"):
            env[v] = "1"
        env["MPLCONFIGDIR"] = str(out_dir / "matplotlib_cache")
        env["XDG_CACHE_HOME"] = str(out_dir / "cache")
        os.makedirs(env["MPLCONFIGDIR"], exist_ok=True)

        print(f"  START {tag}", flush=True)
        with log_path.open("w") as log:
            subprocess.run(cmd, cwd=REPO_ROOT, stdout=log,
                           stderr=subprocess.STDOUT, env=env, check=True)
        produced = list(staging.glob("*.csv"))
        if len(produced) != 1:
            raise RuntimeError(f"Expected 1 CSV in {staging}, got {len(produced)}")
        shutil.move(str(produced[0]), raw_path)
        staging.rmdir()

    with raw_path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    summary = []
    total   = len(CIRCUITS) * len(RATES_HZ)
    n       = 0

    for circ in CIRCUITS:
        for rate_hz in RATES_HZ:
            n += 1
            print(f"\n[{n}/{total}] {circ['label']}  rate={rate_hz} Hz", flush=True)
            try:
                rows = run_condition(circ, rate_hz, NUM_RUNS, smoke=args.smoke)
                m    = _metric(rows, circ)
                summary.append({
                    "circuit": circ["key"],
                    "label":   circ["label"],
                    "rate_hz": rate_hz,
                    "delay_ns": round(1e9 / rate_hz),
                    "metric":  circ["metric"],
                    "value":   round(m, 5),
                    "n":       len(rows),
                })
                print(f"  DONE  metric={m:.4f} ({len(rows)} shots)", flush=True)
            except Exception as exc:
                print(f"  FAILED: {exc}", flush=True)

    # Write summary
    summary_path = DQC_DIR / "results/rate_sweep/rate_sweep_summary.csv"
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    if summary:
        with summary_path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(summary[0]))
            w.writeheader()
            w.writerows(summary)
    print(f"\nSummary: {summary_path}")


if __name__ == "__main__":
    main()
