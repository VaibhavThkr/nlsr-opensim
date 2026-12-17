"""
Example: Devita force-length curve visualisation
================================================
Demonstrates the pure-Python Devita model — no OpenSim installation needed.
Plots the force-length curves at multiple strain rates to validate parameters
against published Sikidar PLOS ONE figures.

Run:
    python examples/plot_force_curves.py
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

from nlsr_opensim.devita import (
    devita_stress,
    build_force_length_curve,
    plot_force_length_curves,
)

# ── NLSR parameters (adjust to your ligament) ────────────────────────────────
PARAMS = dict(
    alpha=2.0,
    beta=0.05,
    eta=50.0,
    k=300.0,
    max_strain=0.15,
    resting_length=0.04,    # metres
    pcsa_force=400.0,        # N
    area=1.5e-4,             # m²
)

STRAIN_RATES = [0.0, 0.05, 0.1, 0.5, 1.0]   # 1/s
# ─────────────────────────────────────────────────────────────────────────────


def main():
    print("Building Devita force-length curves ...")

    # ── 1. Quick single-point stress check ───────────────────────────────────
    sigma = devita_stress(
        alpha=PARAMS["alpha"], beta=PARAMS["beta"], eta=PARAMS["eta"],
        epsilon=0.10, epsilondot=0.5, k=PARAMS["k"]
    )
    print(f"  Devita stress at ε=0.10, ε̇=0.5/s → σ = {sigma:.4f}")

    # ── 2. Multi strain-rate plot ─────────────────────────────────────────────
    fig = plot_force_length_curves(
        **PARAMS,
        strain_rates=STRAIN_RATES,
        title="NLSR Devita Force-Length Curves\n(Sikidar OpenSim 4.0 Plugin)",
    )
    fig.savefig("devita_force_length.png", dpi=150, bbox_inches="tight")
    print("  Plot saved → devita_force_length.png")

    # ── 3. Sensitivity: vary alpha ────────────────────────────────────────────
    fig2, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig2.suptitle("Parameter Sensitivity — Devita Model", fontsize=13, fontweight="bold")

    param_sweep = [
        ("alpha", [1.5, 2.0, 2.5, 3.0], "Weibull shape α"),
        ("beta",  [0.03, 0.05, 0.08, 0.12], "Weibull scale β"),
        ("eta",   [20.0, 50.0, 100.0, 200.0], "Viscosity η"),
    ]

    colors = plt.cm.plasma(np.linspace(0.15, 0.85, 4))

    for ax, (param_name, values, xlabel) in zip(axes, param_sweep):
        for val, color in zip(values, colors):
            p = {**PARAMS, param_name: val}
            lam, fm = build_force_length_curve(
                alpha=p["alpha"], beta=p["beta"], eta=p["eta"],
                k=p["k"], max_strain=p["max_strain"],
                resting_length=p["resting_length"],
                pcsa_force=p["pcsa_force"], area=p["area"],
                epsilondot=0.1,
            )
            ax.plot(lam, fm, color=color, linewidth=2,
                    label=f"{param_name}={val}")
        ax.set_xlabel("Stretch ratio λ = L / L₀", fontsize=11)
        ax.set_ylabel("Norm. Force F / F_max", fontsize=11)
        ax.set_title(xlabel, fontsize=11, fontweight="bold")
        ax.legend(fontsize=9)
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.xaxis.set_minor_locator(ticker.AutoMinorLocator())

    fig2.tight_layout()
    fig2.savefig("devita_sensitivity.png", dpi=150, bbox_inches="tight")
    print("  Sensitivity plot saved → devita_sensitivity.png")
    plt.show()


if __name__ == "__main__":
    main()
