"""
nlsr_opensim.simulation
=======================
Run a full OpenSim forward dynamics simulation with the NLSR plugin loaded,
producing .sto (Storage) output files for states and forces.

The simulation pipeline:
  1. Load model (.osim) + plugin DLL
  2. Optionally configure NLSR ligament parameters
  3. Initialise system + state
  4. Set up reporters (ForceReporter, StatesTrajectoryReporter)
  5. Integrate using RungeKuttaMersonIntegrator
  6. Write .sto outputs to a specified directory
"""

from __future__ import annotations
import os
import time
from pathlib import Path
from typing import Optional, Dict


def _osim():
    try:
        import opensim as osim
        return osim
    except ImportError:
        raise ImportError("OpenSim Python bindings required. pip install opensim")


class NLSRSimulation:
    """
    High-level runner for OpenSim simulations that use the NLSR plugin.

    Parameters
    ----------
    model_path  : str — path to the .osim model file
    plugin_path : str — path to the compiled NLSR plugin DLL (osimPlugin.dll)

    Examples
    --------
    >>> from nlsr_opensim import NLSRSimulation
    >>> sim = NLSRSimulation(
    ...     model_path='models/elbow.osim',
    ...     plugin_path='plugins/osimPlugin.dll',
    ... )
    >>> sim.configure(initial_time=0.0, final_time=1.0, output_dir='results/')
    >>> results = sim.run()
    >>> print(results.forces_sto)   # path to ForceReporter output
    """

    def __init__(
        self,
        model_path: str,
        plugin_path: Optional[str] = None,
        mode: str = "auto",
    ):
        from nlsr_opensim.plugin import NLSRPlugin

        self.model_path = Path(model_path).resolve()
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")

        if mode not in ("auto", "native", "plugin_free"):
            raise ValueError(f"Invalid mode '{mode}'. Choose 'auto', 'native', or 'plugin_free'.")
        self.mode = mode

        resolved_dll = NLSRPlugin.find_dll(plugin_path)
        self.plugin_path: Optional[Path] = resolved_dll

        if mode == "native" and self.plugin_path is None:
            raise FileNotFoundError(
                "Native mode requested but NLSR plugin DLL was not found.\n"
                "Run NLSRPlugin.build() or use mode='plugin_free' (no DLL needed)."
            )

        self._model = None

        # Simulation settings (set via configure())
        self.initial_time: float = 0.0
        self.final_time: float = 1.0
        self.step_size: float = 0.0005
        self.integrator_accuracy: float = 1e-5
        self.output_dir: Optional[Path] = None
        self.output_prefix: str = "simulation"
        self.report_forces: bool = True
        self.report_states: bool = True
        self.cpp_compat: bool = True
        self.motion_file: Optional[Path] = None

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def configure(
        self,
        initial_time: float = 0.0,
        final_time: float = 1.0,
        output_dir: str = "./results",
        output_prefix: str = "simulation",
        integrator_accuracy: float = 1e-5,
        step_size: float = 0.0005,
        report_forces: bool = True,
        report_states: bool = True,
        cpp_compat: bool = True,
        motion_file: Optional[str] = None,
    ) -> "NLSRSimulation":
        """
        Set simulation parameters.

        Parameters
        ----------
        initial_time        : start time (s)
        final_time          : end time (s)
        output_dir          : directory where .sto files are written
        output_prefix       : filename prefix for output files
        integrator_accuracy : RK Merson integrator tolerance
        step_size           : integration step size (s) for plugin-free mode
        report_forces       : write ForceReporter .sto file
        report_states       : write states .sto file
        cpp_compat          : True (default) reproduces the native NLSR plugin's
                              0.01 strain shift; False uses the unshifted De Vita law

        Returns
        -------
        self (fluent)
        """
        self.initial_time = float(initial_time)
        self.final_time = float(final_time)
        self.step_size = float(step_size)
        self.output_dir = Path(output_dir).resolve()
        self.output_prefix = output_prefix
        self.integrator_accuracy = float(integrator_accuracy)
        self.report_forces = report_forces
        self.report_states = report_states
        self.cpp_compat = cpp_compat
        self.motion_file = Path(motion_file).resolve() if motion_file else None
        self.output_dir.mkdir(parents=True, exist_ok=True)
        return self

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self) -> "SimulationResults":
        """
        Execute the simulation.

        In ``auto`` mode, uses the native compiled DLL if available and
        compatible; otherwise runs automatically in plugin-free mode (no DLL
        required).

        Returns
        -------
        SimulationResults : object with paths to all generated .sto files
        """
        if self.output_dir is None:
            self.configure()

        use_native = self.mode == "native" or (
            self.mode == "auto" and self.plugin_path is not None
        )

        if use_native:
            try:
                return self._run_native()
            except Exception as exc:
                if self.mode == "native":
                    raise
                print(
                    f"[NLSR] Native plugin load/run unavailable ({exc}); "
                    "falling back to plugin-free mode."
                )

        from nlsr_opensim.plugin_free import (
            run_plugin_free_analysis,
            run_plugin_free_simulation,
        )

        if self.motion_file is not None:
            return run_plugin_free_analysis(
                model_path=self.model_path,
                motion_file=self.motion_file,
                output_dir=self.output_dir,
                output_prefix=self.output_prefix,
                initial_time=self.initial_time,
                final_time=self.final_time,
                report_forces=self.report_forces,
                cpp_compat=self.cpp_compat,
            )

        return run_plugin_free_simulation(
            model_path=self.model_path,
            output_dir=self.output_dir,
            output_prefix=self.output_prefix,
            initial_time=self.initial_time,
            final_time=self.final_time,
            step_size=self.step_size,
            integrator_accuracy=self.integrator_accuracy,
            report_forces=self.report_forces,
            report_states=self.report_states,
            cpp_compat=self.cpp_compat,
        )

    def _run_native(self) -> "SimulationResults":
        osim = _osim()

        # 1. Load plugin
        print(f"[NLSR] Loading plugin: {self.plugin_path.name}")
        try:
            osim.LoadOpenSimLibrary(str(self.plugin_path), True)
        except TypeError:
            osim.LoadOpenSimLibrary(str(self.plugin_path))

        # 2. Load model
        print(f"[NLSR] Loading model : {self.model_path.name}")
        model = osim.Model(str(self.model_path))
        model.setUseVisualizer(False)

        forces_path = str(self.output_dir / f"{self.output_prefix}_forces.sto")
        states_path = str(self.output_dir / f"{self.output_prefix}_states.sto")

        # 3. Attach reporters
        if self.report_forces:
            force_reporter = osim.ForceReporter(model)
            force_reporter.setName("ForceReporter")
            model.addAnalysis(force_reporter)

        # 4. Initialise system
        state = model.initSystem()
        model.equilibrateMuscles(state)

        # 5. Set up manager / integrator
        manager = osim.Manager(model)
        manager.setIntegratorAccuracy(self.integrator_accuracy)
        state.setTime(self.initial_time)
        manager.initialize(state)

        # 6. Integrate
        print(f"[NLSR] Simulating {self.initial_time:.3f}s → {self.final_time:.3f}s ...")
        t_start = time.perf_counter()
        state = manager.integrate(self.final_time)
        elapsed = time.perf_counter() - t_start
        print(f"[NLSR] Done in {elapsed:.2f}s")

        # 7. Write states
        if self.report_states:
            sto = (
                manager.getStateStorage()
                if hasattr(manager, "getStateStorage")
                else manager.getStatesStorage()
            )
            if hasattr(sto, "print"):
                sto.print(states_path)
            elif hasattr(sto, "printToFile"):
                sto.printToFile(states_path, "w")
            else:
                osim.STOFileAdapter.write(manager.getStatesTable(), states_path)
            print(f"[NLSR] States  → {states_path}")

        # 8. Write forces
        if self.report_forces:
            force_storage = force_reporter.getForceStorage()
            force_storage.print(forces_path) if hasattr(force_storage, "print") else force_storage.printToFile(forces_path, "w")
            print(f"[NLSR] Forces  → {forces_path}")

        return SimulationResults(
            forces_sto=forces_path if self.report_forces else None,
            states_sto=states_path if self.report_states else None,
            model_path=str(self.model_path),
            elapsed_seconds=elapsed,
        )

    # ------------------------------------------------------------------
    # Model access
    # ------------------------------------------------------------------

    def get_model(self):
        """
        Return a pre-loaded OpenSim Model object (plugin DLL is loaded).
        Useful for modifying ligament parameters before calling run().
        """
        osim = _osim()
        osim.LoadOpenSimLibrary(str(self.plugin_path))
        model = osim.Model(str(self.model_path))
        self._model = model
        return model

    def save_model(self, output_path: str) -> None:
        """
        Save the (modified) model to a new .osim file.
        Call get_model() first to load and modify the model.
        """
        if self._model is None:
            raise RuntimeError("No model loaded. Call get_model() first.")
        self._model.printToXML(str(output_path))
        print(f"[NLSR] Model saved → {output_path}")


class SimulationResults:
    """
    Container returned by NLSRSimulation.run() holding paths to output files.

    Attributes
    ----------
    forces_sto      : str or None — path to ForceReporter .sto file
    states_sto      : str or None — path to states .sto file
    model_path      : str         — path to the model used
    elapsed_seconds : float       — wall-clock simulation time
    """

    def __init__(
        self,
        forces_sto: Optional[str],
        states_sto: Optional[str],
        model_path: str,
        elapsed_seconds: float,
    ):
        self.forces_sto = forces_sto
        self.states_sto = states_sto
        self.model_path = model_path
        self.elapsed_seconds = elapsed_seconds

    def __repr__(self) -> str:
        return (
            f"SimulationResults(\n"
            f"  forces_sto = '{self.forces_sto}'\n"
            f"  states_sto = '{self.states_sto}'\n"
            f"  elapsed    = {self.elapsed_seconds:.2f}s\n"
            f")"
        )
