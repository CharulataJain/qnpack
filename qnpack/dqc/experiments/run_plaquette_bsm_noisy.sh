#!/bin/bash
# Plaquette noisy sweep — all params from the paper's noisy column:
#   1q=1e-5, 2q=1e-4, T1=600ms, T2=60ms, ε=0.96, η=0.69,
#   emission_duration=7220000ns, retry_duration=75000ns,
#   photon_loss=0.045/km (0.2dB/km), fiber_depol=0.002
#
# 1QPU:  magic entanglement (no cross-QPU entanglement)
# 2QPU:  BSM entanglement
# n_steps: 0 2 4 5 6 10  (1D and 2D lattices)
#
# Run from: /Users/cjain/Documents/Repositories/charu-qnpack/qnpack
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
DQC=qnpack/dqc
BASE=$DQC/experiments/plaquette_baseline.yml
OUT=$DQC/results/plaquette_sweep
N_STEPS=(0 2 4 5 6 10)
RUNS=500

run_one() {
  local qpu=$1 lattice=$2 n=$3
  local qasm cfg tag outdir

  if [ "$lattice" = "1d" ]; then
    qasm_stem="9qubit_${qpu}qpu_plaq121_obc_L9_g1.000_dt0.1000"
  else
    qasm_stem="9qubit_${qpu}qpu_plaq2d121_obc_Lx3_Ly3_g1.000_dt0.1000"
  fi
  # qasm is relative to base_dir (DQC)
  qasm="qasm/plaquette_sweep/${qasm_stem}_n${n}.qasm"
  tag="${lattice}_${qpu}qpu_bsm_noisy_n${n}"
  outdir="$OUT/${lattice}_${qpu}qpu_bsm_noisy"
  cfg="/tmp/plaq_bsm_noisy_${tag}.yml"
  mkdir -p "$outdir"

  if [ ! -f "$DQC/$qasm" ]; then
    echo "MISSING QASM $DQC/$qasm — skipping $tag"; return
  fi
  if ls "$outdir"/*_n${n}*.csv >/dev/null 2>&1; then
    echo "SKIP $tag (CSV exists)"; return
  fi

  python3 - "$BASE" "$cfg" "$qasm" "$qpu" <<'PYEOF'
import sys, yaml
base_path, cfg_path, qasm_path, qpu = sys.argv[1:5]
with open(base_path) as f:
    cfg = yaml.safe_load(f)

cfg["circuit"]["qasm_file"] = qasm_path
cfg["circuit"]["pre_schedule_entanglement"] = False

# Entanglement: BSM for 2QPU, magic for 1QPU
if qpu == "2":
    cfg["entanglement"]["method"] = "bsm"
    cfg.setdefault("bsm", {})
    cfg["bsm"]["retry_duration"]       = 75000      # ns (75µs between retries)
    cfg["bsm"]["max_emission_retries"] = 90
    cfg["bsm"]["coupling_efficiency"]  = 1.0
    cfg["bsm"]["deterministic_bsm"]   = True
    cfg["bsm"]["error_on_fail"]        = False
    cfg["bsm"]["detector_wait_factor"] = 1.05
    cfg["bsm"]["detection_window"]     = 4320000
    cfg["bsm"]["system_delay"]         = 0
else:
    cfg["entanglement"]["method"] = "magic"
    cfg["entanglement"]["magic_state_delay_ns"] = 0

# Gate noise (applies to both)
cfg["qpu"]["two_q_depolar_prob"]     = 1.0e-4
cfg["qpu"]["one_q_depolar_prob"]     = 1.0e-5
# Emission (1G ion trap first-attempt duration)
cfg["qpu"]["emission_fidelity"]      = 0.96        # ion-photon ent. error 4e-2
cfg["qpu"]["collection_efficiency"]  = 0.69
cfg["qpu"]["emission_duration"]      = 7220000     # ns (first emission attempt)
# Memory decoherence
cfg["memory"]["T1"] = 600_000_000   # ns = 600 ms
cfg["memory"]["T2"] =  60_000_000   # ns =  60 ms
# Channel noise: 0.2 dB/km → p_loss_length=0.045/km
cfg["channel"]["photon_loss"]        = 0.045
cfg["channel"]["init_photon_loss"]   = 0
cfg["channel"]["fiber_depolar_rate"] = 0.002
cfg["channel"]["time_independent"]   = True
# Gate durations
cfg["gate_durations"]["one_q_gate_duration"] = 5000
cfg["gate_durations"]["two_q_gate_duration"] = 10700
# Runs
cfg["sim"]["iterations"] = 500

with open(cfg_path, "w") as f:
    yaml.safe_dump(cfg, f, sort_keys=False)
print(f"  Config written: {cfg_path}")
PYEOF

  echo "START $tag -> $outdir"
  python3 -m qnpack.dqc.sim \
    -p "$cfg" -b "$DQC" -o "$outdir" -n "$RUNS" \
    > "$outdir/${tag}.log" 2>&1

  produced=$(ls -t "$outdir"/*.csv 2>/dev/null | head -1)
  if [ -n "$produced" ]; then
    mv "$produced" "$outdir/${tag}.csv"
    echo "DONE  $tag -> $(basename "$produced")"
  else
    echo "ERROR $tag: no CSV (see $outdir/${tag}.log)"
  fi
}

echo "=== Plaquette BSM noisy sweep: 1QPU (magic) + 2QPU (BSM) ==="
for lattice in 1d 2d; do
  for n in "${N_STEPS[@]}"; do
    run_one 1 "$lattice" "$n"   # 1QPU magic noisy
  done
done

for lattice in 1d 2d; do
  for n in "${N_STEPS[@]}"; do
    run_one 2 "$lattice" "$n"   # 2QPU BSM noisy
  done
done

echo "ALL DONE"
