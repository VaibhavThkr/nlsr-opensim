# nlsr-opensim

**Self-Contained Python & MATLAB API for Arnab Sikidar's NLSR (Non-Linear Strain Rate) OpenSim Plugin**

The NLSR plugin introduces `NonLinearLigament`: a viscoelastic ligament model that computes strain-rate-dependent forces using the De Vita–Slaughter constitutive model.

`nlsr-opensim` **eliminates traditional OpenSim plugin installation**:
- **Plugin-Free Mode (Default when no DLL is present):** Runs `NonLinearLigament` models directly on stock OpenSim 4.x (`pip install opensim` or OpenSim MATLAB) with **no C++ compilation, no `osimPlugin.dll`, and no OpenSim GUI setup**.
- **Bundled C++ Source + One-Command Auto-Builder:** The original NLSR C++ source is bundled inside the package (`nlsr_python/cpp_src/`). If you have an OpenSim 4.x C++ SDK installed and want native C++ speed, run `nlsr-build-plugin` (or `NLSRPlugin.build()`) to compile and bundle `osimPlugin.dll` automatically.

> **Reference:** Sikidar, A., & Kalyanasundaram, D. (2019). *An open-source plugin for OpenSim® to model the non-linear behaviour of dense connective tissues of the human knee at variable strain rates.* Computers in Biology and Medicine, 110, 186–195. [doi:10.1016/j.compbiomed.2019.05.021](https://doi.org/10.1016/j.compbiomed.2019.05.021) | SimTK: [simtk.org/projects/nlsrv1](https://simtk.org/projects/nlsrv1)

---

## Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| OpenSim | 4.x (`pip install opensim` or desktop SDK) | Works without compiling any plugin |
| Python | ≥ 3.8 | Tested on Python 3.11 + OpenSim 4.6 |
| MATLAB | R2019b or later (with OpenSim MATLAB API) | Optional, for MATLAB workflows |
| numpy, pandas, scipy, matplotlib | ≥ 1.21 / 1.3 / 1.7 / 3.4 | Installed automatically via `pip` |
| CMake + Visual Studio *(optional)* | CMake ≥ 3.2, VS 2017–2022 | Only needed if you run `nlsr-build-plugin` |

---

## Python: Installation

```bash
cd nlsr-opensim
pip install -e .
```

Verify your environment:

```python
from nlsr_opensim import NLSRPlugin
NLSRPlugin.setup_check()
```

---

## Quick Start: Python (Zero Plugin Setup)

```python
from nlsr_opensim import (
    NLSRSimulation,
    NLSRResults,
    parse_nlsr_ligaments_from_osim,
    update_nlsr_params_in_osim,
)
from nlsr_opensim.devita import plot_force_length_curves

MODEL = r"models\elbow.osim"

# 1. Inspect or update <NonLinearLigament> parameters directly in XML (no DLL needed)
specs = parse_nlsr_ligaments_from_osim(MODEL)
update_nlsr_params_in_osim(MODEL, "aaUCL", {"resting_length": 0.042, "eta": 75.0}, "models/elbow_updated.osim")

# 2. Run simulation (auto-uses plugin-free mode if no DLL is built)
sim = NLSRSimulation("models/elbow_updated.osim")
result = sim.configure(final_time=2.0, step_size=0.0005, output_dir="results/").run()

# Or run prescribed kinematics from a .mot trajectory
res_ik = NLSRSimulation("models/knee.osim").configure(motion_file="flexion_40ms.mot").run()

# 3. Read .sto results
res = NLSRResults(result.forces_sto)
tension = res.get_tension("aaUCL")      # pd.Series, time-indexed
print(tension.describe())

# 4. Plot De Vita–Slaughter force-length curve offline (no OpenSim needed)
plot_force_length_curves(
    alpha=2.0, beta=0.05, eta=50.0, k=300.0,
    max_strain=0.15, resting_length=0.04,
    pcsa_force=400.0, area=1.5e-4,
    strain_rates=[0.0, 0.1, 0.5, 1.0],
)
```

### Optional: Auto-Build the Native C++ Plugin

If you have an OpenSim 4.x C++ SDK installed (containing `OpenSimConfig.cmake`):

```bash
nlsr-build-plugin
# or specify SDK path:
nlsr-build-plugin --opensim-dir "C:\OpenSim 4.0"
```

This compiles the bundled C++ source and places `osimPlugin.dll` inside `nlsr_python/bin/` and `nlsr_matlab/bin/`, where `NLSRPlugin.load()`, `NLSRSimulation`, and `nlsr_load_plugin` discover it automatically.

---

## Python API Reference

### `NLSRPlugin`

| Method | Description |
|---|---|
| `NLSRPlugin.find_dll(dll_path=None)` | Auto-locate bundled or installed `osimPlugin.dll` |
| `NLSRPlugin.build(opensim_dir=None)` | Compile bundled C++ source into `bin/` |
| `NLSRPlugin.load(dll_path=None, auto_build=False)` | Load plugin DLL (auto-discovers if omitted) |
| `NLSRPlugin.check_registration()` | Returns `True` if `NonLinearLigament` is registered |
| `NLSRPlugin.setup_check(dll_path=None)` | Print diagnostic summary |

### Plugin-Free XML & Conversion Utilities

| Function | Description |
|---|---|
| `parse_nlsr_ligaments_from_osim(model_path)` | Parse all `<NonLinearLigament>` specs without OpenSim/DLL |
| `update_nlsr_params_in_osim(model_path, name, updates, output_path=None)` | Update NLSR parameters directly in `.osim` XML |
| `convert_osim_to_plugin_free(model_path, output_path)` | Convert `<NonLinearLigament>` elements to `<PathActuator>` |

### `NLSRLigament` & `NLSRParams`

| Symbol | Description |
|---|---|
| `NLSRLigament(name, params)` | Wrapper for creating/updating a `NonLinearLigament` |
| `.add_path_point(body, [x, y, z])` | Add a path point (chainable) |
| `.add_to_model(model)` | Insert into an OpenSim model |
| `NLSRLigament.from_model(model, name)` | Read existing ligament from model |
| `.set_params(**kwargs)` / `.get_params()` | Update or read parameters (`resting_length`, `pcsa_force`, `eta`, `alpha`, `beta`, `k`, `area`, `max_strain`) |

### `NLSRSimulation`

| Method | Description |
|---|---|
| `NLSRSimulation(model_path, plugin_path=None, mode="auto")` | Create runner (`mode`: `"auto"`, `"native"`, or `"plugin_free"`) |
| `.configure(initial_time=0.0, final_time=1.0, output_dir="./results", output_prefix="simulation", integrator_accuracy=1e-5, step_size=0.0005, report_forces=True, report_states=True, cpp_compat=True, motion_file=None)` | Set simulation options (chainable); see *Matching the native plugin* below |
| `.run()` | Execute simulation → `SimulationResults` (`forces_sto`, `states_sto`, `elapsed_seconds`) |

### Matching the native plugin (`cpp_compat`)

Plugin-free mode reproduces Sikidar's compiled NLSR plugin by default (`cpp_compat=True` in Python, `opt.cpp_compat = true` in MATLAB). The original `NonLinearLigament.cpp` starts its stress curve 0.01 strain later than the De Vita formula, and this mode applies the same shift, so results match the native plugin and the studies published with it.

Set `cpp_compat=False` only if you deliberately want the unshifted De Vita law; it gives higher forces than the native plugin (e.g. at 3% stretch on the knee `LCL_r`, about 53 N instead of about 23 N).

Plugin-free mode never reports negative ligament tension (a ligament cannot push). The native plugin can report negative tension when a ligament shortens quickly; compare against it with negative values set to zero.

### `NLSRResults`

| Method | Description |
|---|---|
| `NLSRResults(sto_path)` | Load an OpenSim `.sto` file |
| `.get_tension(lig_name)` | `pd.Series` of tension (N), time-indexed |
| `.get_strain(lig_name, L0)` | `pd.Series` of engineering strain |
| `.get_strain_rate(lig_name, L0)` | `pd.Series` of strain rate (1/s) |
| `.get_all_forces()` | Full `pd.DataFrame` |
| `.summary()` | Summary statistics (`mean`, `min`, `max`, `std`) |

### De Vita–Slaughter Model (Pure Python, No OpenSim Needed)

```python
from nlsr_opensim.devita import devita_stress, build_force_length_curve

sigma = devita_stress(alpha=2.0, beta=0.05, eta=50.0,
                      epsilon=0.10, epsilondot=0.5, k=300.0)

lambda_vals, force_multiplier = build_force_length_curve(
    alpha=2.0, beta=0.05, eta=50.0, k=300.0,
    max_strain=0.15, resting_length=0.04,
    pcsa_force=400.0, area=1.5e-4, epsilondot=0.1,
)
```

---

## MATLAB: Setup & Quick Start

Add `nlsr_matlab/` to your MATLAB path (and configure OpenSim 4.x via `<OpenSim_Install>/Models/Code/Matlab/configureOpenSim.m`):

```matlab
addpath('nlsr_matlab');
```

### Quick Start: MATLAB (No DLL Needed)

```matlab
% Run simulation directly (auto-uses plugin-free mode if no DLL is found)
opt.final_time  = 2.0;
opt.step_size   = 0.0005;
opt.output_dir  = 'results/elbow';
r = nlsr_run_simulation('models/elbow.osim', '', opt);

% Read tension from .sto
[t, tension] = nlsr_get_tension(r.forces_sto, 'aaUCL');
plot(t, tension);
xlabel('Time (s)'); ylabel('Tension (N)');

% Plot force-length curve offline (no OpenSim needed)
p.alpha=2; p.beta=0.05; p.eta=50; p.k=300;
p.max_strain=0.15; p.resting_length=0.04; p.pcsa_force=400; p.area=1.5e-4;
nlsr_plot_curve(p, [0, 0.1, 0.5, 1.0]);
```

### MATLAB API Reference

| Function | Description |
|---|---|
| `nlsr_load_plugin(dllPath)` | Auto-discover and load plugin DLL (optional) |
| `nlsr_run_simulation(modelPath, dllPath, options)` | Run simulation in native or plugin-free mode → `.sto` paths |
| `nlsr_read_sto(stoPath)` | Parse `.sto` → MATLAB table |
| `nlsr_get_tension(stoPath, ligName)` | Extract `[time, tension]` vectors |
| `nlsr_set_params(model, name, params)` | Update NLL params on a model |
| `nlsr_get_params(model, name)` | Read NLL params → struct |
| `nlsr_add_ligament(model, name, bodyA, locA, bodyB, locB, params)` | Add new NLL to model |
| `nlsr_devita_stress(α, β, η, ε, ε̇, k)` | Scalar De Vita–Slaughter stress (no OpenSim) |
| `nlsr_force_length_curve(params, ε̇, n)` | Build `[lambda, force_multiplier]` arrays |
| `nlsr_plot_curve(params, strainRates)` | Plot force-length at multiple strain rates |

---

## Running Tests

```bash
pytest tests/ -v
```

Includes **33** unit and integration tests covering the De Vita–Slaughter constitutive model, `NLSRParams` / `NLSRLigament`, bundled C++ source verification, `.osim` XML conversion, prescribed-kinematics analysis, and an end-to-end plugin-free OpenSim simulation.

---

## Project Structure

```
nlsr-opensim/
├── .github/workflows/           CI test workflow (pytest)
├── nlsr_python/                 Python package (installed as `nlsr_opensim`)
│   ├── __init__.py
│   ├── plugin.py                Plugin DLL auto-discovery, loader, diagnostics
│   ├── builder.py               Automated CMake/MSVC builder (`nlsr-build-plugin`)
│   ├── plugin_free.py           Plugin-free XML converter, forward & IK analysis engine
│   ├── ligament.py              NLSRLigament & NLSRParams wrapper classes
│   ├── devita.py                Pure-Python De Vita–Slaughter constitutive model
│   ├── simulation.py            High-level simulation runner (auto/native/plugin_free)
│   ├── results.py               .sto file parser (pandas)
│   ├── batch.py                 Batch model/simulation utilities
│   └── cpp_src/                 Bundled NLSR OpenSim 4.0 C++ source + CMakeLists.txt
├── nlsr_matlab/                 MATLAB function library
│   ├── nlsr_*.m                 Core simulation, parameter, STO & De Vita functions
│   └── examples/                MATLAB usage examples
├── examples/
│   ├── basic_usage.py           XML inspection & parameter updates
│   ├── plot_force_curves.py     Pure-Python De Vita force-length curve plots
│   └── run_simulation.py        End-to-end simulation & .sto results extraction
├── tests/                       pytest suite (33 tests)
├── CITATION.cff                 Citation metadata (CFF 1.2.0)
├── codemeta.json                CodeMeta 2.0 metadata
├── LICENSE                      MIT License + Sikidar attribution
├── pyproject.toml
└── setup.py
```

---

## License

MIT License. Copyright (c) 2026 Vidyasagar K E Ch, Arnab Sikidar.  
Third-party attribution: bundled C++ source in `nlsr_python/cpp_src/` is derived from Sikidar et al., NLSR plugin for OpenSim ([simtk.org/projects/nlsrv1](https://simtk.org/projects/nlsrv1)).
