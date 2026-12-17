"""
Example: Basic NLSR API Usage (Plugin-Free XML Inspection & Parameter Updates)
=============================================================================
Demonstrates how to inspect and update <NonLinearLigament> parameters in any
OpenSim 4.x .osim model without compiling or loading a C++ plugin DLL.

Run:
    python examples/basic_usage.py
"""

from nlsr_opensim import (
    NLSRPlugin,
    parse_nlsr_ligaments_from_osim,
    update_nlsr_params_in_osim,
)

MODEL_PATH = r"models/elbow.osim"          # path to your .osim file
OUTPUT_PATH = r"models/elbow_updated.osim"


def main():
    # 1. Print environment diagnostic
    NLSRPlugin.setup_check()

    # 2. Parse <NonLinearLigament> specs directly from .osim XML (no DLL needed)
    specs = parse_nlsr_ligaments_from_osim(MODEL_PATH)
    print(f"\nFound {len(specs)} NonLinearLigament structures.")
    if "aaUCL" in specs:
        print("\nCurrent aaUCL parameters:")
        for key, val in specs["aaUCL"].params.to_dict().items():
            print(f"  {key:20s} = {val}")

    # 3. Update parameters and write a new .osim model
    update_nlsr_params_in_osim(
        MODEL_PATH,
        "aaUCL",
        {
            "resting_length": 0.040,
            "pcsa_force": 400.0,
            "eta": 75.0,
            "alpha": 2.0,
            "beta": 0.05,
            "k": 300.0,
            "area": 1.5e-4,
            "max_strain": 0.15,
        },
        output_path=OUTPUT_PATH,
    )
    print(f"\nUpdated model saved -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
