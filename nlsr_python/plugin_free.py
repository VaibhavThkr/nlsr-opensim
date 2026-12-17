"""
nlsr_opensim.plugin_free
========================
Plugin-free NLSR support for OpenSim 4.x (Python & MATLAB).

Allows running OpenSim forward dynamics simulations with ``NonLinearLigament``
models WITHOUT compiling ``osimPlugin.dll``, WITHOUT copying files into
``C:\\OpenSim 4.0\\plugins\\``, and WITHOUT any OpenSim GUI plugin setup.

How it works
------------
1. Parses ``<NonLinearLigament>`` elements from the ``.osim`` XML file,
   extracting all Devita constitutive parameters and ``<GeometryPath>``.
2. Replaces each ``<NonLinearLigament>`` in a temporary model with a standard
   OpenSim ``<PathActuator>`` (``optimal_force = 1.0``) preserving the exact
   anatomical path points and wrapping objects.
3. Steps ``opensim.Manager`` forward at ``step_size`` (default 0.002 s),
   computing the exact Devita viscoelastic force from instantaneous path
   length and lengthening speed at each step and applying it via
   ``PathActuator.setOverrideActuation()``.
4. Writes standard OpenSim ``_forces.sto`` and ``_states.sto`` files
   compatible with ``NLSRResults`` and MATLAB ``nlsr_read_sto``.
"""

from __future__ import annotations
import math
import tempfile
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from nlsr_opensim.devita import devita_stress
from nlsr_opensim.ligament import NLSRParams


# XML tag names used by NonLinearLigament.h -> NLSRParams field names
_XML_TO_PARAM = {
    "resting_length": "resting_length",
    "pcsa_force": "pcsa_force",
    "eta_a": "eta",
    "alphaa_a": "alpha",
    "beta_a": "beta",
    "ka_a": "k",
    "areaa_a": "area",
    "max_strain": "max_strain",
}

_PARAM_TO_XML = {v: k for k, v in _XML_TO_PARAM.items()}


@dataclass
class LigamentSpec:
    """Parsed NonLinearLigament specification from .osim XML."""
    name: str
    params: NLSRParams
    applies_force: bool = True


def _read_float(elem: ET.Element, tag: str, default: float) -> float:
    child = elem.find(tag)
    if child is not None and child.text is not None:
        try:
            return float(child.text.strip())
        except ValueError:
            pass
    return default


def _read_bool(elem: ET.Element, tag: str, default: bool = True) -> bool:
    child = elem.find(tag)
    if child is not None and child.text is not None:
        return child.text.strip().lower() in ("true", "1", "yes")
    return default


def parse_nlsr_ligaments_from_osim(model_path: str | Path) -> Dict[str, LigamentSpec]:
    """
    Parse all ``<NonLinearLigament>`` definitions from an ``.osim`` XML file
    without needing OpenSim or the compiled plugin DLL.
    """
    tree = ET.parse(str(model_path))
    root = tree.getroot()
    specs: Dict[str, LigamentSpec] = {}
    defaults = NLSRParams()

    for elem in root.iter("NonLinearLigament"):
        name = elem.attrib.get("name", "").strip()
        if not name:
            continue
        params = NLSRParams(
            resting_length=_read_float(elem, "resting_length", defaults.resting_length),
            pcsa_force=_read_float(elem, "pcsa_force", defaults.pcsa_force),
            eta=_read_float(elem, "eta_a", defaults.eta),
            alpha=_read_float(elem, "alphaa_a", defaults.alpha),
            beta=_read_float(elem, "beta_a", defaults.beta),
            k=_read_float(elem, "ka_a", defaults.k),
            area=_read_float(elem, "areaa_a", defaults.area),
            max_strain=_read_float(elem, "max_strain", defaults.max_strain),
        )
        applies = _read_bool(elem, "appliesForce", True)
        specs[name] = LigamentSpec(name=name, params=params, applies_force=applies)

    return specs


def update_nlsr_params_in_osim(
    model_path: str | Path,
    ligament_name: str,
    updates: Dict[str, float],
    output_path: Optional[str | Path] = None,
) -> Path:
    """
    Update ``<NonLinearLigament>`` parameters directly in an ``.osim`` XML file
    without needing the compiled plugin DLL.
    """
    src = Path(model_path).resolve()
    dst = Path(output_path).resolve() if output_path else src

    tree = ET.parse(str(src))
    root = tree.getroot()

    target = None
    for elem in root.iter("NonLinearLigament"):
        if elem.attrib.get("name") == ligament_name:
            target = elem
            break

    if target is None:
        raise KeyError(f"No <NonLinearLigament name='{ligament_name}'> found in {src}")

    for param_key, val in updates.items():
        if param_key not in _PARAM_TO_XML:
            raise AttributeError(
                f"Unknown NLSR parameter '{param_key}'. "
                f"Valid parameters: {list(_PARAM_TO_XML.keys())}"
            )
        xml_tag = _PARAM_TO_XML[param_key]
        child = target.find(xml_tag)
        if child is None:
            child = ET.SubElement(target, xml_tag)
        child.text = repr(float(val))

    tree.write(str(dst), encoding="utf-8", xml_declaration=True)
    return dst


def convert_osim_to_plugin_free(
    model_path: str | Path,
    output_path: str | Path,
    param_overrides: Optional[Dict[str, NLSRParams]] = None,
) -> Tuple[Path, Dict[str, LigamentSpec]]:
    """
    Convert an ``.osim`` file containing ``<NonLinearLigament>`` elements into a
    standard OpenSim ``.osim`` file using ``<PathActuator>`` elements (preserving
    ``<GeometryPath>`` and wrapping objects).
    """
    src = Path(model_path).resolve()
    dst = Path(output_path).resolve()
    specs = parse_nlsr_ligaments_from_osim(src)

    if param_overrides:
        for name, p in param_overrides.items():
            if name in specs:
                specs[name].params = p

    tree = ET.parse(str(src))
    root = tree.getroot()

    for elem in root.iter("NonLinearLigament"):
        name = elem.attrib.get("name", "").strip()
        geom_path = elem.find("GeometryPath")
        applies_elem = elem.find("appliesForce")

        # Transform <NonLinearLigament> in-place into <PathActuator>
        elem.tag = "PathActuator"
        for child in list(elem):
            elem.remove(child)

        if applies_elem is not None:
            elem.append(applies_elem)
        if geom_path is not None:
            elem.append(geom_path)

        opt_f = ET.SubElement(elem, "optimal_force")
        opt_f.text = "1.0"
        min_c = ET.SubElement(elem, "min_control")
        min_c.text = "0.0"
        max_c = ET.SubElement(elem, "max_control")
        max_c.text = "1000000.0"

        if name not in specs:
            specs[name] = LigamentSpec(name=name, params=NLSRParams())

    dst.parent.mkdir(parents=True, exist_ok=True)
    tree.write(str(dst), encoding="utf-8", xml_declaration=True)
    return dst, specs


def compute_devita_force(
    params: NLSRParams,
    length: float,
    lengthening_speed: float,
    cpp_compat: bool = True,
) -> float:
    """
    Compute instantaneous NLSR ligament tension (Newtons).

    By default (``cpp_compat=True``), reproduces the ``0.01`` strain-index
    shift of Sikidar's original ``NonLinearLigament.cpp`` (where
    ``pxx = [0; p]`` shifts ``A[k] = stress(0.01*(k-1))``), so that forces
    match the native NLSR plugin and the studies published with it.

    With ``cpp_compat=False``, evaluates the unshifted De Vita constitutive
    integral at ``epsilon = ln(L / L0)``. This gives higher forces than the
    native plugin and is offered for model-development use only.

    Negative values are clamped to zero (a ligament cannot push); the native
    plugin does not clamp and can report negative tension.
    """
    L0 = params.resting_length
    if L0 <= 0.0 or length <= L0:
        return 0.0

    lam = length / L0
    epsilon = math.log(lam)
    if cpp_compat:
        epsilon = max(0.0, epsilon - 0.01)
        if epsilon <= 0.0:
            return 0.0
    epsilondot = lengthening_speed / L0

    sigma = devita_stress(
        alpha=params.alpha,
        beta=params.beta,
        eta=params.eta,
        epsilon=epsilon,
        epsilondot=epsilondot,
        k=params.k,
    )
    return max(0.0, sigma * params.area)


def _write_forces_sto(
    path: Path,
    times: List[float],
    columns: List[str],
    rows: List[List[float]],
) -> None:
    """Write a standard OpenSim Storage (.sto) file."""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("ForceReporter\n")
        fh.write("version=1\n")
        fh.write(f"nRows={len(times)}\n")
        fh.write(f"nColumns={1 + len(columns)}\n")
        fh.write("inDegrees=no\n")
        fh.write("endheader\n")
        fh.write("\t".join(["time"] + columns) + "\n")
        for t, vals in zip(times, rows):
            line = "\t".join([f"{t:.8f}"] + [f"{v:.8f}" for v in vals])
            fh.write(line + "\n")


def run_plugin_free_simulation(
    model_path: Path,
    output_dir: Path,
    output_prefix: str = "simulation",
    initial_time: float = 0.0,
    final_time: float = 1.0,
    step_size: float = 0.0005,
    integrator_accuracy: float = 1e-5,
    report_forces: bool = True,
    report_states: bool = True,
    param_overrides: Optional[Dict[str, NLSRParams]] = None,
    cpp_compat: bool = True,
):
    """
    Execute a plugin-free NLSR simulation in stock OpenSim 4.x and write
    ``_forces.sto`` and ``_states.sto``.
    """
    import opensim as osim
    from nlsr_opensim.simulation import SimulationResults

    output_dir.mkdir(parents=True, exist_ok=True)
    t_wall = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="nlsr_pf_", ignore_cleanup_errors=True) as tmp:
        converted_osim = Path(tmp) / f"{model_path.stem}_plugin_free.osim"
        _, specs = convert_osim_to_plugin_free(
            model_path, converted_osim, param_overrides=param_overrides
        )

        model = osim.Model(str(converted_osim))
        model.setUseVisualizer(False)
        state = model.initSystem()
        state.setTime(initial_time)

        # Resolve PathActuator references for each NLSR ligament
        actuators: Dict[str, osim.PathActuator] = {}
        force_set = model.getForceSet()
        for lig_name, spec in specs.items():
            if not spec.applies_force:
                continue
            if force_set.contains(lig_name):
                pa = osim.PathActuator.safeDownCast(force_set.get(lig_name))
                if pa is not None:
                    pa.overrideActuation(state, True)
                    actuators[lig_name] = pa

        manager = osim.Manager(model)
        manager.setIntegratorAccuracy(integrator_accuracy)
        manager.initialize(state)

        lig_names = list(actuators.keys())
        times: List[float] = []
        force_rows: List[List[float]] = []

        def _eval_and_record(cur_state: osim.State) -> None:
            model.realizeVelocity(cur_state)
            # Pass 1: read kinematics & compute forces before modifying discrete state
            row = []
            for name in lig_names:
                gp = actuators[name].getGeometryPath()
                L = gp.getLength(cur_state)
                Ldot = gp.getLengtheningSpeed(cur_state)
                row.append(
                    compute_devita_force(
                        specs[name].params, L, Ldot, cpp_compat=cpp_compat
                    )
                )
            # Pass 2: apply override actuations, then realizeDynamics once
            for name, f_val in zip(lig_names, row):
                actuators[name].setOverrideActuation(cur_state, f_val)
            times.append(cur_state.getTime())
            force_rows.append(row)
            model.realizeDynamics(cur_state)

        _eval_and_record(state)

        t_cur = initial_time
        while t_cur < final_time - 1e-12:
            t_next = min(t_cur + step_size, final_time)
            state = manager.integrate(t_next)
            _eval_and_record(state)
            t_cur = t_next

        forces_path: Optional[Path] = None
        states_path: Optional[Path] = None

        if report_forces:
            forces_path = output_dir / f"{output_prefix}_forces.sto"
            _write_forces_sto(forces_path, times, lig_names, force_rows)

        if report_states:
            states_path = output_dir / f"{output_prefix}_states.sto"
            if hasattr(manager, "getStatesTable") and hasattr(osim, "STOFileAdapter"):
                osim.STOFileAdapter.write(manager.getStatesTable(), str(states_path))
            else:
                sto = (
                    manager.getStateStorage()
                    if hasattr(manager, "getStateStorage")
                    else manager.getStatesStorage()
                )
                if hasattr(sto, "printToFile"):
                    sto.printToFile(str(states_path), "w")
                else:
                    sto.print(str(states_path))

    elapsed = time.perf_counter() - t_wall
    print(f"[nlsr-opensim] Plugin-free simulation complete in {elapsed:.2f} s")

    return SimulationResults(
        forces_sto=forces_path,
        states_sto=states_path,
        model_path=model_path,
        elapsed_seconds=elapsed,
    )


def run_plugin_free_analysis(
    model_path: Path,
    motion_file: Path,
    output_dir: Path,
    output_prefix: str = "analysis",
    initial_time: Optional[float] = None,
    final_time: Optional[float] = None,
    report_forces: bool = True,
    param_overrides: Optional[Dict[str, NLSRParams]] = None,
    cpp_compat: bool = True,
):
    """
    Evaluate NLSR ligament forces along a prescribed ``.mot`` / ``.sto``
    kinematics trajectory (matching OpenSim ``AnalyzeTool`` + ``ForceReporter``)
    without requiring the compiled plugin DLL.
    """
    import opensim as osim
    from nlsr_opensim.simulation import SimulationResults

    output_dir.mkdir(parents=True, exist_ok=True)
    t_wall = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="nlsr_pfa_", ignore_cleanup_errors=True) as tmp:
        converted_osim = Path(tmp) / f"{model_path.stem}_plugin_free.osim"
        _, specs = convert_osim_to_plugin_free(
            model_path, converted_osim, param_overrides=param_overrides
        )

        model = osim.Model(str(converted_osim))
        state = model.initSystem()

        sto = osim.Storage(str(motion_file))
        if sto.isInDegrees():
            model.getSimbodyEngine().convertDegreesToRadians(sto)
        n_rows = sto.getSize()
        degree = 5 if n_rows >= 6 else (3 if n_rows >= 4 else 1)
        splines = osim.GCVSplineSet(degree, sto)
        labels = [
            sto.getColumnLabels().get(i)
            for i in range(1, sto.getColumnLabels().getSize())
        ]

        coord_set = model.updCoordinateSet()
        force_set = model.getForceSet()
        actuators: Dict[str, osim.PathActuator] = {}
        for lig_name, spec in specs.items():
            if spec.applies_force and force_set.contains(lig_name):
                pa = osim.PathActuator.safeDownCast(force_set.get(lig_name))
                if pa is not None:
                    actuators[lig_name] = pa
        lig_names = list(actuators.keys())

        all_times = [sto.getStateVector(r).getTime() for r in range(sto.getSize())]
        if initial_time is not None:
            all_times = [t for t in all_times if t >= initial_time - 1e-12]
        if final_time is not None:
            all_times = [t for t in all_times if t <= final_time + 1e-12]

        v_vec = osim.Vector(1, 0.0)
        da = (
            osim.StdVectorInt([0])
            if hasattr(osim, "StdVectorInt")
            else osim.ArrayInt(0, 1)
        )
        force_rows: List[List[float]] = []

        for t in all_times:
            state.setTime(t)
            v_vec.set(0, t)
            for cname in labels:
                if coord_set.contains(cname):
                    c = coord_set.get(cname)
                    sp = splines.get(cname)
                    c.setValue(state, sp.calcValue(v_vec), False)
                    c.setSpeedValue(state, sp.calcDerivative(da, v_vec))
            model.assemble(state)
            model.realizeVelocity(state)

            row = []
            for name in lig_names:
                gp = actuators[name].getGeometryPath()
                L = gp.getLength(state)
                Ldot = gp.getLengtheningSpeed(state)
                row.append(
                    compute_devita_force(
                        specs[name].params, L, Ldot, cpp_compat=cpp_compat
                    )
                )
            force_rows.append(row)

        forces_path: Optional[Path] = None
        if report_forces:
            forces_path = output_dir / f"{output_prefix}_forces.sto"
            _write_forces_sto(forces_path, all_times, lig_names, force_rows)

    elapsed = time.perf_counter() - t_wall
    print(f"[nlsr-opensim] Plugin-free prescribed analysis complete in {elapsed:.2f} s")

    return SimulationResults(
        forces_sto=forces_path,
        states_sto=None,
        model_path=model_path,
        elapsed_seconds=elapsed,
    )
