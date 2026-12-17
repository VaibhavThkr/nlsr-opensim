"""
nlsr_opensim.batch
==================
Batch processing utilities for running multiple NLSR simulations across
a directory of .osim model files.
"""

from __future__ import annotations
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
import traceback

from nlsr_opensim.simulation import NLSRSimulation, SimulationResults
from nlsr_opensim.ligament import NLSRLigament, NLSRParams


def batch_update_models(
    model_dir: str,
    params_map: Dict[str, Dict[str, float]],
    plugin_path: str,
    output_dir: str,
    glob_pattern: str = "*.osim",
) -> List[str]:
    """
    Update NLSR ligament parameters across all .osim files in a directory
    and save modified models to an output directory.

    Parameters
    ----------
    model_dir    : str — directory containing .osim files
    params_map   : dict mapping ligament name → param dict
                   e.g. {'aaUCL': {'resting_length': 0.04, 'pcsa_force': 400.0}, ...}
    plugin_path  : str — path to osimPlugin.dll
    output_dir   : str — where to save updated models
    glob_pattern : str — file pattern (default '*.osim')

    Returns
    -------
    List[str] — paths to all saved updated model files

    Examples
    --------
    >>> from nlsr_opensim.batch import batch_update_models
    >>> params = {
    ...     'aaUCL': {'resting_length': 0.04, 'pcsa_force': 400.0},
    ...     'paUCL': {'resting_length': 0.035, 'pcsa_force': 350.0},
    ... }
    >>> updated = batch_update_models(
    ...     model_dir='models/',
    ...     params_map=params,
    ...     plugin_path='plugins/osimPlugin.dll',
    ...     output_dir='models_updated/',
    ... )
    """
    try:
        import opensim as osim
        osim.LoadOpenSimLibrary(str(Path(plugin_path).resolve()))
    except ImportError:
        raise ImportError("OpenSim Python bindings required. pip install opensim")

    model_dir = Path(model_dir)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    model_files = sorted(model_dir.glob(glob_pattern))
    if not model_files:
        print(f"[batch] No files matching '{glob_pattern}' in {model_dir}")
        return []

    saved = []
    for model_file in model_files:
        print(f"[batch] Processing: {model_file.name}")
        try:
            import opensim as osim
            model = osim.Model(str(model_file))

            for lig_name, params_dict in params_map.items():
                try:
                    lig = NLSRLigament.from_model(model, lig_name)
                    lig.set_params(**params_dict)
                    print(f"         ✓ {lig_name} updated")
                except (KeyError, TypeError) as e:
                    print(f"         ✗ {lig_name}: {e}")

            out_path = out_dir / model_file.name
            model.printToXML(str(out_path))
            saved.append(str(out_path))
            print(f"         → saved: {out_path.name}")

        except Exception as e:
            print(f"[batch] ERROR processing {model_file.name}: {e}")
            traceback.print_exc()

    print(f"\n[batch] Done. {len(saved)}/{len(model_files)} models updated.")
    return saved


def batch_run_simulations(
    model_dir: str,
    plugin_path: str,
    output_dir: str,
    final_time: float = 1.0,
    initial_time: float = 0.0,
    integrator_accuracy: float = 1e-5,
    glob_pattern: str = "*.osim",
    output_prefix_from_model: bool = True,
) -> List[SimulationResults]:
    """
    Run simulations for all .osim files in a directory and collect results.

    Parameters
    ----------
    model_dir        : str — directory of .osim models to simulate
    plugin_path      : str — path to osimPlugin.dll
    output_dir       : str — root output directory (sub-folders per model)
    final_time       : float — simulation end time in seconds
    initial_time     : float — simulation start time in seconds
    integrator_accuracy : float — integrator tolerance
    glob_pattern     : str — file glob pattern
    output_prefix_from_model : bool — use model filename as output prefix

    Returns
    -------
    List[SimulationResults]

    Examples
    --------
    >>> results_list = batch_run_simulations(
    ...     model_dir='models/',
    ...     plugin_path='plugins/osimPlugin.dll',
    ...     output_dir='results/',
    ...     final_time=2.0,
    ... )
    >>> for r in results_list:
    ...     print(r.forces_sto)
    """
    model_dir = Path(model_dir)
    out_root = Path(output_dir)
    model_files = sorted(model_dir.glob(glob_pattern))

    if not model_files:
        print(f"[batch_sim] No files matching '{glob_pattern}' in {model_dir}")
        return []

    all_results = []
    for model_file in model_files:
        prefix = model_file.stem if output_prefix_from_model else "simulation"
        sub_dir = out_root / model_file.stem

        print(f"\n[batch_sim] ── {model_file.name} ──")
        try:
            sim = NLSRSimulation(
                model_path=str(model_file),
                plugin_path=plugin_path,
            )
            sim.configure(
                initial_time=initial_time,
                final_time=final_time,
                output_dir=str(sub_dir),
                output_prefix=prefix,
                integrator_accuracy=integrator_accuracy,
            )
            result = sim.run()
            all_results.append(result)
        except Exception as e:
            print(f"[batch_sim] ERROR: {model_file.name}: {e}")
            traceback.print_exc()

    print(f"\n[batch_sim] Completed {len(all_results)}/{len(model_files)} simulations.")
    return all_results


def save_params_to_json(
    params_map: Dict[str, Dict[str, float]], output_path: str
) -> None:
    """
    Save a parameter map to a JSON file for reproducibility.

    Parameters
    ----------
    params_map  : dict mapping ligament name → param dict
    output_path : str — path to write JSON file
    """
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(params_map, f, indent=2)
    print(f"[batch] Parameters saved → {output_path}")


def load_params_from_json(json_path: str) -> Dict[str, Dict[str, float]]:
    """
    Load a parameter map from a JSON file.

    Parameters
    ----------
    json_path : str — path to JSON file created by save_params_to_json()

    Returns
    -------
    dict mapping ligament name → param dict
    """
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)
