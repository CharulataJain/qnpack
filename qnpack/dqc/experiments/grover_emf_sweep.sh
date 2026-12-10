#!/bin/bash
# Sweep ion-photon entanglement fidelity for Grover 4-qubit 2QPU and 3QPU.
# All other params fixed to noisy column (Table 1):
#   1q=1e-5, 2q=1e-4, T1=600ms, T2=60ms, collection_efficiency=0.69,
#   emission_duration=7220000ns, retry_duration=75000ns,
#   photon_loss=0.045/km, fiber_depolar=0.002, method=bsm
#
# Sweep: emission_fidelity in {1.00, 0.99, 0.98, 0.97, 0.96, 0.95}
#
# Run from: /Users/cjain/Documents/Repositories/charu-qnpack/qnpack
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
DQC=qnpack/dqc
OUTDIR=$DQC/results/grover_emf_sweep
ANALYSIS=$DQC/analysis
mkdir -p "$OUTDIR"
N_RUNS=500
EMF_VALUES=(1.00 0.99 0.98 0.97 0.96 0.95)

run_one() {
  local qpu=$1 emf=$2
  local base_yml="$DQC/grover_4_noisy_${qpu}qpu.yml"
  local tag="grover4_${qpu}qpu_emf${emf}"
  local cfg="/tmp/${tag}.yml"

  if ls "$OUTDIR"/${tag}*.csv 2>/dev/null | grep -q .; then
    echo "SKIP $tag (exists)"
    return
  fi

  python3 - "$base_yml" "$cfg" "$emf" <<'PYEOF'
import sys, yaml
base_path, cfg_path, emf = sys.argv[1:4]
with open(base_path) as f:
    cfg = yaml.safe_load(f)
cfg['qpu']['emission_fidelity'] = float(emf)
with open(cfg_path, 'w') as f:
    yaml.safe_dump(cfg, f, sort_keys=False)
print(f"  Config written: emission_fidelity={emf}")
PYEOF

  echo "START $tag"
  python3 -m qnpack.dqc.sim -p "$cfg" -b "$DQC" -o "$OUTDIR" -n "$N_RUNS" \
    > "$OUTDIR/${tag}.log" 2>&1

  latest=$(ls -t "$OUTDIR"/*.csv 2>/dev/null | head -1)
  if [ -n "$latest" ]; then
    mv "$latest" "$OUTDIR/${tag}.csv"
    cp "$OUTDIR/${tag}.csv" "$ANALYSIS/${tag}.csv"
    echo "DONE  $tag -> analysis/${tag}.csv"
  else
    echo "ERROR $tag: no CSV produced (see $OUTDIR/${tag}.log)"
    exit 1
  fi
}

echo "=== Grover 4-qubit EMF sweep: 2QPU then 3QPU ==="
for emf in "${EMF_VALUES[@]}"; do
  run_one 2 "$emf"
done
for emf in "${EMF_VALUES[@]}"; do
  run_one 3 "$emf"
done

echo ""
echo "ALL DONE — CSVs in $OUTDIR and $ANALYSIS"
