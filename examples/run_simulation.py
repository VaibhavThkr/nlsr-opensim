"""
Example: Run a Full NLSR Simulation and Extract Results
=======================================================
Demonstrates the plugin-free simulation pipeline on stock OpenSim 4.x:
  1. Run forward dynamics (or prescribed-kinematics analysis via motion_file)
  2. Read ForceReporter .sto output with NLSRResults
  3. Extract ligament tension time series and print summary statistics

Run:
    python examples/run_simulation.py
"""

import matplotlib.pyplot as plt
from nlsr_opensim import NLSRSimulation, NLSRResults

MODEL_PATH = r"models/elbow.osim"
OUTPUT_DIR = r"results/elbow_sim"
FINAL_TIME = 2.0  # seconds

LIGAMENTS_OF_INTEREST = ["aaUCL", "paUCL", "caUCL"]


def main():
    # 1. Configure and run simulation (plugin-free by default; auto-uses DLL if built)
    sim = NLSRSimulation(model_path=MODEL_PATH)
    sim.configure(
        initial_time=0.0,
        final_time=FINAL_TIME,
        step_size=0.0005,
        output_dir=OUTPUT_DIR,
        output_prefix="elbow",
        integrator_accuracy=1e-5,
        report_forces=True,
        report_states=True,
    )
    result = sim.run()
    print(result)

    # 2. Load force results
    res = NLSRResults(result.forces_sto)
    print(f"\nAvailable columns: {res.columns[:10]}")

    # 3. Plot tension for selected ligaments
    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=300)
    for lig_name in LIGAMENTS_OF_INTEREST:
        try:
            tension = res.get_tension(lig_name)
            ax.plot(tension.index, tension.values, linewidth=2.0, label=lig_name)
        except KeyError as exc:
            print(f"Skipping {lig_name}: {exc}")

    ax.set_title("NLSR Ligament Tensions", fontweight="bold")
    ax.set_xlabel("Time (s)", fontweight="bold")
    ax.set_ylabel("Tension (N)", fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend()

    fig.tight_layout()
    plot_path = f"{OUTPUT_DIR}/tension_plot.png"
    fig.savefig(plot_path, dpi=300)
    print(f"\nPlot saved -> {plot_path}")

    # 4. Summary statistics
    print("\nForce summary:")
    print(res.summary().to_string())


if __name__ == "__main__":
    main()
