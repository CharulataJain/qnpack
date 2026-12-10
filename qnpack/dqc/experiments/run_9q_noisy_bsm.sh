#!/bin/bash
# Run 9-qubit Grover and QAOA noisy BSM simulations.
# Same hardware params as 4q noisy BSM (from paper noisy column).
# Results copied to analysis/ for notebook comparison.
#
# Run from: /Users/cjain/Documents/Repositories/charu-qnpack/qnpack
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
DQC=qnpack/dqc
OUTDIR=$DQC/results/noisy_bsm_9q
ANALYSIS=$DQC/analysis
N_RUNS=500
mkdir -p "$OUTDIR"

run_one() {
  local cfg=$1 label=$2
  echo ""
  echo "=== START: $label ==="
  python3 -m qnpack.dqc.sim -p "$DQC/$cfg" -b "$DQC" -o "$OUTDIR" -n "$N_RUNS" \
    > "$OUTDIR/${label}.log" 2>&1
  latest=$(ls -t "$OUTDIR"/*.csv 2>/dev/null | head -1)
  if [ -z "$latest" ]; then
    echo "ERROR: no CSV produced for $label"; exit 1
  fi
  mv "$latest" "$OUTDIR/${label}.csv"
  cp "$OUTDIR/${label}.csv" "$ANALYSIS/${label}.csv"
  echo "DONE: $label -> analysis/${label}.csv"
}

echo "=== 9-qubit noisy BSM: Grover 2/3QPU + QAOA 2/3QPU ==="
run_one grover_9_noisy_2qpu.yml  grover_9q_2qpu_noisy_bsm
run_one grover_9_noisy_3qpu.yml  grover_9q_3qpu_noisy_bsm
run_one qaoa_9_noisy_2qpu.yml    qaoa_9q_2qpu_noisy_bsm
run_one qaoa_9_noisy_3qpu.yml    qaoa_9q_3qpu_noisy_bsm

echo ""
echo "ALL DONE — results in $OUTDIR and $ANALYSIS"
echo "Re-run analysis notebooks to refresh plots."
