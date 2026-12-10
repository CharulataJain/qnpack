"""Request-to-ready timing and hierarchical Bell-pair averages."""

from pathlib import Path

import netsquid as ns
import pytest

from qnpack.dqc.protocols.entanglement_timing import EntanglementTimingTracker
from qnpack.dqc.protocols.switch import SwitchedEntanglementWorker
from qnpack.dqc.results import (
    mean_entanglement_time_across_runs,
    mean_entanglement_time_per_run,
    to_dataframe,
)
from qnpack.dqc.sim import DQCSimulation
from qnpack.dqc.simulation import _run_isolated

DQC_DIR = Path(__file__).resolve().parents[1] / 'qnpack' / 'dqc'


def _run_jobs_in_process(jobs, max_workers, total_runs, strip_none=True):
    results = [_run_isolated(j) for j in jobs]
    return [r for r in results if r is not None] if strip_none else results


def test_pair_finishes_when_both_endpoints_are_ready():
    tracker = EntanglementTimingTracker()
    start_ns = ns.SECOND
    tracker.start('pair', {1, 2}, start_ns)
    tracker.endpoint_ready('pair', 1, start_ns + ns.NANOSECOND)
    assert tracker.durations_s == {}
    tracker.endpoint_ready('pair', 2, start_ns + ns.SECOND)
    assert tracker.durations_s['pair'] == pytest.approx(1)


def test_across_runs_uses_per_run_means():
    rows = [
        {'run': 0, 'entanglement_durations': {'a': 1, 'b': 3}},
        {'run': 1, 'entanglement_durations': {'c': 10}},
    ]
    assert mean_entanglement_time_per_run(rows[0]) == pytest.approx(2)
    assert mean_entanglement_time_per_run(rows[1]) == pytest.approx(10)
    assert mean_entanglement_time_across_runs(rows) == pytest.approx(6)

    entry = {
        'noise_label': 'test', 'col_names': [], 'results': rows,
        'mean_entl_time_s': mean_entanglement_time_across_runs(rows),
        'two_q_prob': 0, 'one_q_prob': 0, 'emission_fidelity': 1,
        'collection_efficiency': 1, 'T1': 1, 'T2': 1,
        'one_q_gate_duration': 0, 'two_q_gate_duration': 0,
        'photon_loss': 0, 'init_photon_loss': 0, 'fiber_depolar_rate': 0,
    }
    df = to_dataframe([entry])
    assert df['entl_time_s'].tolist() == pytest.approx([2, 10])
    assert df['mean_entl_time_s'].tolist() == pytest.approx([6, 6])


def test_bsm_duration_includes_forced_retry(monkeypatch, tmp_path):
    original_emit = SwitchedEntanglementWorker._emit_photon
    failed_once = set()

    def fail_first_emission(self, position):
        if self.qpu_protocol.qpu_id not in failed_once:
            failed_once.add(self.qpu_protocol.qpu_id)
            return False
        return original_emit(self, position)

    monkeypatch.setattr(
        SwitchedEntanglementWorker, '_emit_photon', fail_first_emission
    )
    monkeypatch.setattr(
        DQCSimulation, '_execute_jobs', staticmethod(_run_jobs_in_process)
    )
    monkeypatch.chdir(tmp_path)
    sim = DQCSimulation(
        parameter_file=str(DQC_DIR / 'parameters.yml'),
        base_dir=str(DQC_DIR), output_dir=str(tmp_path),
    )
    sim.cfg.sim.formalism = 'KET'
    sim.cfg.circuit.mode = 'cisco_v2'
    sim.cfg.circuit.qasm_file = 'qasm/test_magic_v2.qasm'
    sim.cfg.entanglement.method = 'bsm'
    retry_wait_ns = sim.cfg.gate_durations.two_q_gate_duration
    sim.cfg.bsm.retry_duration = retry_wait_ns

    result = sim.start(num_runs=1)[0]
    durations = result['results'][0]['entanglement_durations']
    assert failed_once == {1, 2}
    assert len(durations) == 2
    assert max(durations.values()) >= sim.cfg.bsm.detection_window / ns.SECOND


def test_asymmetric_and_double_emission_loss_stay_sub_hundred_us(
    monkeypatch, tmp_path
):
    """Single-sided and double collection losses stay in lockstep at MHz pace."""
    original_emit = SwitchedEntanglementWorker._emit_photon
    call_counts = {1: 0, 2: 0}

    def scripted_emission(self, position):
        qid = self.qpu_protocol.qpu_id
        idx = call_counts[qid]
        call_counts[qid] = idx + 1
        # Attempt 0: QPU 1 loses photon while QPU 2 emits (asymmetric loss).
        if idx == 0 and qid == 1:
            return False
        # Attempt 1: both QPUs lose their photon (double loss -> 500 ns timeout).
        if idx == 1:
            return False
        return original_emit(self, position)

    monkeypatch.setattr(
        SwitchedEntanglementWorker, '_emit_photon', scripted_emission
    )
    monkeypatch.setattr(
        DQCSimulation, '_execute_jobs', staticmethod(_run_jobs_in_process)
    )
    monkeypatch.chdir(tmp_path)
    sim = DQCSimulation(
        parameter_file=str(DQC_DIR / 'parameters.yml'),
        base_dir=str(DQC_DIR), output_dir=str(tmp_path),
    )
    sim.cfg.sim.formalism = 'KET'
    sim.cfg.circuit.mode = 'cisco_v2'
    sim.cfg.circuit.qasm_file = 'qasm/test_magic_v2.qasm'
    sim.cfg.entanglement.method = 'bsm'
    sim.cfg.qpu.collection_efficiency = 1.0
    sim.cfg.bsm.coupling_efficiency = 1.0

    result = sim.start(num_runs=1)[0]
    durations = result['results'][0]['entanglement_durations']
    assert call_counts[1] >= 4 and call_counts[2] >= 4
    assert len(durations) == 2
    # Both Bell pairs must finish in tens of microseconds (never multi-ms).
    assert max(durations.values()) < 100e-6

