#!/bin/bash
# Re-run Grover and QAOA noisy BSM for 2QPU and 3QPU with corrected params:
#   photon_loss=0.045/km, fiber_depolar=0.002, T1=600ms, T2=60ms,
#   emission_fidelity=0.96, collection_efficiency=0.69,
#   emission_duration=7220000ns, retry_duration=75000ns, method=bsm
#
# 1QPU (magic) is unaffected by photon_loss — keep existing results.
#
# Run from: /Users/cjain/Documents/Repositories/charu-qnpack/qnpack
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
DQC=qnpack/dqc
OUTDIR=$DQC/results/noisy_bsm
ANALYSIS=$DQC/analysis
N_RUNS=500

run_and_copy() {
  local cfg=$1 label=$2
  echo ""
  echo "=== START: $label ==="
  python3 -m qnpack.dqc.sim -p "$DQC/$cfg" -b "$DQC" -o "$OUTDIR" -n "$N_RUNS"
  # Grab most recent CSV produced
  latest=$(ls -t "$OUTDIR"/*.csv 2>/dev/null | head -1)
  if [ -z "$latest" ]; then
    echo "ERROR: no CSV produced for $label"; exit 1
  fi
  echo "DONE: $label -> $latest"
  cp "$latest" "$ANALYSIS/${label}.csv"
  echo "Copied to analysis/${label}.csv"
}

echo "=== Noisy BSM re-run: Grover 2QPU + 3QPU, QAOA 2QPU + 3QPU ==="
run_and_copy grover_4_noisy_2qpu.yml  grover_4q_2qpu_noisy
run_and_copy grover_4_noisy_3qpu.yml  grover_4q_3qpu_noisy
run_and_copy qaoa_4_noisy_2qpu.yml    qaoa_4q_2qpu_noisy
run_and_copy qaoa_4_noisy_3qpu.yml    qaoa_4q_3qpu_noisy

echo ""
echo "ALL DONE — analysis/ updated. Re-run combined_4q_9q_analysis.ipynb to refresh plots."
