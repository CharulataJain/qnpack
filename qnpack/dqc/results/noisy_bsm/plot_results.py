"""
Bar charts for 4-qubit QAOA and Grover noisy BSM simulations.
Style matches existing qnpack analysis notebooks.
"""
import pandas as pd
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
from pathlib import Path

matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42
plt.rcParams.update({
    "font.size": 13,
    "axes.titlesize": 15,
    "axes.labelsize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
})

RESULTS_DIR = Path(__file__).parent
NOISELESS_DIR = RESULTS_DIR.parent  # results/

# ── Colour palette ─────────────────────────────────────────────────────────────
C1QPU  = "#4C72B0"   # blue
C2QPU  = "#DD8452"   # orange
C3QPU  = "#55A868"   # green
COLORS = [C1QPU, C2QPU, C3QPU]

# ── Helpers ────────────────────────────────────────────────────────────────────
def load_dist(csv_path, n_bits=4):
    df = pd.read_csv(csv_path)
    df['bs'] = df['bitstring'].astype(str).str.zfill(n_bits)
    total = len(df)
    vc = df['bs'].value_counts()
    prob = (vc / total).rename('prob')
    return prob, total

def top_states(prob, n=12):
    return prob.nlargest(n)

def sem_binom(p, n):
    """Standard error of proportion (binomial)."""
    return np.sqrt(p * (1 - p) / n)


# ══════════════════════════════════════════════════════════════════════════════
# QAOA — ring C4 MaxCut
# ══════════════════════════════════════════════════════════════════════════════
qaoa_files = {
    "1 QPU (noiseless)": NOISELESS_DIR / "qaoa_4_1qpu_1000iter_nopresched.csv",
    "2 QPU (noiseless)": NOISELESS_DIR / "qaoa_4_2qpu_1000iter_nopresched.csv",
    "3 QPU (noiseless)": NOISELESS_DIR / "qaoa_4_3qpu_1000iter_nopresched.csv",
    "1 QPU (noisy)":     RESULTS_DIR   / "qaoa_4_1qpu_500iter_nopresched.csv",
    "2 QPU (noisy)":     RESULTS_DIR   / "qaoa_4_2qpu_500iter_nopresched.csv",
    "3 QPU (noisy)":     RESULTS_DIR   / "qaoa_4_3qpu_500iter_nopresched.csv",
}

# ── Figure 1: top-N bitstring distribution per QPU config (noisy vs noiseless) ─
fig, axes = plt.subplots(2, 3, figsize=(15, 8), sharey=False)
fig.suptitle("4-qubit QAOA (ring C4 MaxCut) — Bitstring distributions\n"
             "Noisy: 1q=1e-5, 2q=1e-4, T2=60ms, BSM ε=0.96, η=0.69",
             fontsize=14, y=1.02)

qaoa_configs = [
    ("1 QPU (noiseless)", "1 QPU (noisy)",  "1 QPU"),
    ("2 QPU (noiseless)", "2 QPU (noisy)",  "2 QPU"),
    ("3 QPU (noiseless)", "3 QPU (noisy)",  "3 QPU"),
]

for col, (nl_key, noisy_key, title) in enumerate(qaoa_configs):
    for row, (key, color, label) in enumerate([
        (nl_key,    "#4C72B0", "Noiseless (1000 runs)"),
        (noisy_key, "#DD8452", "Noisy BSM (500 runs)"),
    ]):
        ax = axes[row, col]
        path = qaoa_files.get(key)
        if path and path.exists():
            prob, n = load_dist(path)
            top = top_states(prob, 12)
            errs = [sem_binom(p, n) for p in top.values]
            bars = ax.bar(range(len(top)), top.values * 100, color=color,
                          alpha=0.85, edgecolor='white', linewidth=0.5)
            ax.errorbar(range(len(top)), top.values * 100, yerr=[e*100 for e in errs],
                        fmt='none', color='black', capsize=3, linewidth=1)
            ax.set_xticks(range(len(top)))
            ax.set_xticklabels(top.index, rotation=45, ha='right', fontsize=9)

            # Highlight MaxCut solutions
            for i, bs in enumerate(top.index):
                if bs in ('0101', '1010'):
                    bars[i].set_edgecolor('#E63946')
                    bars[i].set_linewidth(2)

            # Uniform baseline
            ax.axhline(100/16, ls='--', color='gray', alpha=0.5, linewidth=1,
                       label='Uniform (6.25%)')

            maxcut_pct = (prob.get('0101', 0) + prob.get('1010', 0)) * 100
            ax.set_title(f"{title} — {label}\nMaxCut: {maxcut_pct:.1f}%", fontsize=11)
        ax.set_ylabel("Probability (%)")
        ax.set_xlabel("Bitstring")
        ax.set_ylim(0, None)
        ax.grid(axis='y', alpha=0.3)

plt.tight_layout()
out = RESULTS_DIR / "qaoa_4q_noisy_bsm_distributions.pdf"
plt.savefig(out, bbox_inches='tight')
plt.savefig(str(out).replace('.pdf', '.png'), bbox_inches='tight', dpi=150)
print(f"Saved: {out}")
plt.close()

# ── Figure 2: MaxCut probability 1QPU/2QPU/3QPU noisy vs noiseless (grouped bars) ─
fig2, ax2 = plt.subplots(figsize=(8, 5))

configs = ["1 QPU", "2 QPU", "3 QPU"]
nl_keys  = ["1 QPU (noiseless)", "2 QPU (noiseless)", "3 QPU (noiseless)"]
noisy_keys = ["1 QPU (noisy)",   "2 QPU (noisy)",     "3 QPU (noisy)"]

nl_pcts, nl_errs = [], []
noisy_pcts, noisy_errs = [], []

for nk, sk in zip(nl_keys, noisy_keys):
    for store, pcts, errs in [(nk, nl_pcts, nl_errs), (sk, noisy_pcts, noisy_errs)]:
        p = qaoa_files.get(store)
        if p and p.exists():
            prob, n = load_dist(p)
            mc = prob.get('0101', 0) + prob.get('1010', 0)
            pcts.append(mc * 100)
            errs.append(sem_binom(mc, n) * 100)
        else:
            pcts.append(0); errs.append(0)

x = np.arange(len(configs))
w = 0.35
b1 = ax2.bar(x - w/2, nl_pcts,    w, label='Noiseless (1000 runs)', color=C1QPU, alpha=0.85)
b2 = ax2.bar(x + w/2, noisy_pcts, w, label='Noisy BSM (500 runs)',  color=C2QPU, alpha=0.85)
ax2.errorbar(x - w/2, nl_pcts,    yerr=nl_errs,    fmt='none', color='k', capsize=4)
ax2.errorbar(x + w/2, noisy_pcts, yerr=noisy_errs, fmt='none', color='k', capsize=4)
ax2.axhline(100/8, ls='--', color='gray', alpha=0.5, label='Uniform top-2 (12.5%)')
ax2.set_xticks(x); ax2.set_xticklabels(configs)
ax2.set_ylabel("MaxCut state probability (%)\n(0101 + 1010)")
ax2.set_title("4-qubit QAOA — MaxCut probability vs QPU configuration\n"
              "Noisy: 1q=1e-5, 2q=1e-4, T2=60ms, BSM ε=0.96, η=0.69")
ax2.legend(); ax2.grid(axis='y', alpha=0.3); ax2.set_ylim(0, 80)
for rect, v in zip(b1, nl_pcts):
    ax2.text(rect.get_x()+rect.get_width()/2, v+0.5, f"{v:.1f}%", ha='center', fontsize=9)
for rect, v in zip(b2, noisy_pcts):
    ax2.text(rect.get_x()+rect.get_width()/2, v+0.5, f"{v:.1f}%", ha='center', fontsize=9)

plt.tight_layout()
out2 = RESULTS_DIR / "qaoa_4q_maxcut_noisy_vs_noiseless.pdf"
plt.savefig(out2, bbox_inches='tight')
plt.savefig(str(out2).replace('.pdf', '.png'), bbox_inches='tight', dpi=150)
print(f"Saved: {out2}")
plt.close()


# ══════════════════════════════════════════════════════════════════════════════
# GROVER — target |1011>
# ══════════════════════════════════════════════════════════════════════════════
TARGET_GROVER = '1011'

grover_noisy_files = {
    "1 QPU": RESULTS_DIR / "grover4_1qpu_500iter_nopresched.csv",
    "2 QPU": RESULTS_DIR / "grover4_2qpu_500iter_nopresched.csv",
    "3 QPU": RESULTS_DIR / "grover4_3qpu_500iter_nopresched.csv",
}
grover_nl_files = {
    "1 QPU": NOISELESS_DIR / "grover4_1qpu_1000iter_nopresched.csv",  # may not exist
}

# ── Figure 3: Grover target probability grouped bar ─────────────────────────
fig3, ax3 = plt.subplots(figsize=(7, 5))

grover_configs = ["1 QPU", "2 QPU", "3 QPU"]
gnoisy_pcts, gnoisy_errs = [], []
for cfg in grover_configs:
    p = grover_noisy_files.get(cfg)
    if p and p.exists():
        prob, n = load_dist(p)
        t = prob.get(TARGET_GROVER, 0)
        gnoisy_pcts.append(t * 100)
        gnoisy_errs.append(sem_binom(t, n) * 100)
    else:
        gnoisy_pcts.append(0); gnoisy_errs.append(0)

x3 = np.arange(len(grover_configs))
bars3 = ax3.bar(x3, gnoisy_pcts, 0.5, color=COLORS, alpha=0.85,
                edgecolor='white', linewidth=0.5)
ax3.errorbar(x3, gnoisy_pcts, yerr=gnoisy_errs,
             fmt='none', color='k', capsize=4)
ax3.axhline(100/16, ls='--', color='gray', alpha=0.5, label='Uniform (6.25%)')
ax3.axhline(97.8,   ls=':', color='#4CAF50', alpha=0.7, label='Ideal ~97.8%')
ax3.set_xticks(x3); ax3.set_xticklabels(grover_configs)
ax3.set_ylabel(f"P(|{TARGET_GROVER}⟩) (%)")
ax3.set_title(f"4-qubit Grover — P(target |{TARGET_GROVER}⟩) vs QPU config\n"
              "Noisy BSM (500 runs): 1q=1e-5, 2q=1e-4, T2=60ms, ε=0.96, η=0.69")
ax3.legend(); ax3.grid(axis='y', alpha=0.3); ax3.set_ylim(0, 105)
for bar, v in zip(bars3, gnoisy_pcts):
    ax3.text(bar.get_x()+bar.get_width()/2, v+1, f"{v:.1f}%", ha='center', fontsize=10)
plt.tight_layout()
out3 = RESULTS_DIR / "grover_4q_target_noisy_bsm.pdf"
plt.savefig(out3, bbox_inches='tight')
plt.savefig(str(out3).replace('.pdf', '.png'), bbox_inches='tight', dpi=150)
print(f"Saved: {out3}")
plt.close()

# ── Figure 4: Grover full distribution (1QPU only — most informative) ────────
fig4, axes4 = plt.subplots(1, 3, figsize=(15, 4.5), sharey=False)
fig4.suptitle(f"4-qubit Grover — Full bitstring distributions (Noisy BSM, 500 runs)\n"
              f"Target: |{TARGET_GROVER}⟩  (highlighted red)")

for col, (cfg, color) in enumerate(zip(grover_configs, COLORS)):
    ax = axes4[col]
    p = grover_noisy_files.get(cfg)
    if p and p.exists():
        prob, n = load_dist(p)
        top = top_states(prob, 16)
        errs = [sem_binom(v, n) for v in top.values]
        bars = ax.bar(range(len(top)), top.values*100, color=color,
                      alpha=0.85, edgecolor='white', linewidth=0.5)
        ax.errorbar(range(len(top)), top.values*100, yerr=[e*100 for e in errs],
                    fmt='none', color='black', capsize=3, linewidth=1)
        ax.set_xticks(range(len(top)))
        ax.set_xticklabels(top.index, rotation=45, ha='right', fontsize=9)
        for i, bs in enumerate(top.index):
            if bs == TARGET_GROVER:
                bars[i].set_edgecolor('#E63946')
                bars[i].set_linewidth(2.5)
        ax.axhline(100/16, ls='--', color='gray', alpha=0.5, linewidth=1)
        t = prob.get(TARGET_GROVER, 0)
        ax.set_title(f"{cfg}\nP(target)={t*100:.1f}%", fontsize=12)
    ax.set_ylabel("Probability (%)")
    ax.set_xlabel("Bitstring")
    ax.grid(axis='y', alpha=0.3)

plt.tight_layout()
out4 = RESULTS_DIR / "grover_4q_distributions_noisy_bsm.pdf"
plt.savefig(out4, bbox_inches='tight')
plt.savefig(str(out4).replace('.pdf', '.png'), bbox_inches='tight', dpi=150)
print(f"Saved: {out4}")
plt.close()

print("\nAll plots saved.")
