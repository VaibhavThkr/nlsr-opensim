"""
nlsr_opensim.builder
====================
Automated, zero-manual-step builder for the bundled NLSR C++ plugin.
Detects OpenSim C++ SDK, CMake, and Visual Studio (on Windows) or GCC/Clang,
compiles ``osimPlugin.dll`` (or ``libosimPlugin.so`` / ``.dylib``), and places
it inside the package's ``bin/`` directory so no manual CMake GUI or DLL
copying is ever needed.
"""

from __future__ import annotations
import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional


PACKAGE_DIR = Path(__file__).resolve().parent
CPP_SRC_DIR = PACKAGE_DIR / "cpp_src"
BIN_DIR = PACKAGE_DIR / "bin"


def _plugin_filename() -> str:
    sys_name = platform.system()
    if sys_name == "Windows":
        return "osimPlugin.dll"
    if sys_name == "Darwin":
        return "libosimPlugin.dylib"
    return "libosimPlugin.so"


def get_bundled_dll_path() -> Path:
    """Return the expected path to the bundled compiled plugin inside the package."""
    return BIN_DIR / _plugin_filename()


def find_opensim_sdk(explicit_dir: Optional[str] = None) -> Optional[Path]:
    """
    Search for an OpenSim 4.x C++ SDK installation (containing OpenSimConfig.cmake).
    Returns the root directory if found, else None.
    """
    candidates = []
    if explicit_dir:
        candidates.append(Path(explicit_dir))

    for env_var in ("OPENSIM_INSTALL_DIR", "OPENSIM_HOME", "OpenSim_DIR"):
        val = os.environ.get(env_var)
        if val:
            candidates.append(Path(val))

    if platform.system() == "Windows":
        for root in (Path("C:/"), Path("C:/Program Files"), Path("D:/")):
            if root.exists():
                for d in sorted(root.glob("OpenSim 4*"), reverse=True):
                    candidates.append(d)
                for d in sorted(root.glob("OpenSim*4*"), reverse=True):
                    candidates.append(d)
    else:
        for root in (Path("/opt"), Path("/usr/local"), Path.home()):
            if root.exists():
                for d in sorted(root.glob("opensim*"), reverse=True):
                    candidates.append(d)

    for cand in candidates:
        if not cand.exists():
            continue
        cmake_hits = [
            cand / "cmake" / "OpenSimConfig.cmake",
            cand / "lib" / "cmake" / "OpenSim" / "OpenSimConfig.cmake",
            cand / "sdk" / "cmake" / "OpenSimConfig.cmake",
        ]
        if any(p.exists() for p in cmake_hits):
            return cand
        if (cand / "OpenSimConfig.cmake").exists():
            return cand.parent
    return None


def _find_cmake() -> Optional[str]:
    cmake = shutil.which("cmake")
    if cmake:
        return cmake
    if platform.system() == "Windows":
        for p in (
            Path("C:/Program Files/CMake/bin/cmake.exe"),
            Path("C:/Program Files (x86)/CMake/bin/cmake.exe"),
        ):
            if p.exists():
                return str(p)
    return None


def _find_vs_generator() -> Optional[str]:
    """Detect installed Visual Studio generator on Windows."""
    vswhere = Path(
        os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")
    ) / "Microsoft Visual Studio/Installer/vswhere.exe"
    if vswhere.exists():
        try:
            out = subprocess.check_output(
                [str(vswhere), "-latest", "-property", "installationVersion"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out:
                major = out.split(".")[0]
                mapping = {
                    "17": "Visual Studio 17 2022",
                    "16": "Visual Studio 16 2019",
                    "15": "Visual Studio 15 2017",
                }
                if major in mapping:
                    return mapping[major]
        except Exception:
            pass
    return None


def build_plugin(
    opensim_dir: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> Path:
    """
    Compile the bundled NLSR C++ plugin into ``nlsr_opensim/bin/``.

    Parameters
    ----------
    opensim_dir : str, optional
        Path to OpenSim 4.x C++ SDK directory. Auto-detected if omitted.
    output_dir : str, optional
        Destination directory for the compiled DLL. Defaults to ``nlsr_opensim/bin``.

    Returns
    -------
    Path to the compiled plugin library.
    """
    if not CPP_SRC_DIR.exists():
        raise FileNotFoundError(f"Bundled C++ source directory not found: {CPP_SRC_DIR}")

    cmake_exe = _find_cmake()
    if not cmake_exe:
        raise RuntimeError(
            "CMake not found on PATH. Install CMake (https://cmake.org) or "
            "use NLSRSimulation(..., mode='plugin_free') which needs no C++ compiler."
        )

    sdk_dir = find_opensim_sdk(opensim_dir)
    if not sdk_dir:
        raise RuntimeError(
            "No OpenSim 4.x C++ SDK (with OpenSimConfig.cmake) was found.\n"
            "Note: `pip install opensim` only ships Python runtime DLLs, not C++ headers.\n"
            "Options:\n"
            "  1. Use plugin-free mode (no DLL needed): NLSRSimulation(model_path).run()\n"
            "  2. Or install OpenSim 4.x desktop/SDK and pass opensim_dir='C:/OpenSim 4.x'."
        )

    dest_dir = Path(output_dir).resolve() if output_dir else BIN_DIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    target_file = dest_dir / _plugin_filename()

    with tempfile.TemporaryDirectory(prefix="nlsr_build_") as tmp:
        build_dir = Path(tmp) / "build"
        build_dir.mkdir(parents=True, exist_ok=True)

        cfg_cmd = [
            cmake_exe,
            "-S", str(CPP_SRC_DIR),
            "-B", str(build_dir),
            f"-DOPENSIM_INSTALL_DIR={sdk_dir}",
            "-DCMAKE_BUILD_TYPE=Release",
        ]
        if platform.system() == "Windows":
            gen = _find_vs_generator()
            if gen:
                cfg_cmd.extend(["-G", gen, "-A", "x64"])

        print(f"[nlsr-opensim] Configuring CMake with OpenSim SDK: {sdk_dir}")
        subprocess.run(cfg_cmd, check=True)

        print("[nlsr-opensim] Building Release plugin...")
        subprocess.run(
            [cmake_exe, "--build", str(build_dir), "--config", "Release"],
            check=True,
        )

        matches = list(build_dir.rglob(_plugin_filename()))
        if not matches:
            raise RuntimeError(f"Build succeeded but {_plugin_filename()} was not found in {build_dir}")

        shutil.copy2(matches[0], target_file)
        print(f"[nlsr-opensim] Plugin built and bundled at: {target_file}")

        matlab_bin = PACKAGE_DIR.parent / "nlsr_matlab" / "bin"
        if matlab_bin.parent.exists():
            matlab_bin.mkdir(parents=True, exist_ok=True)
            shutil.copy2(matches[0], matlab_bin / _plugin_filename())

    return target_file


def main() -> None:
    """CLI entry point: ``nlsr-build-plugin``."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Build the bundled NLSR C++ OpenSim plugin automatically."
    )
    parser.add_argument("--opensim-dir", help="Path to OpenSim 4.x SDK directory")
    parser.add_argument("--output-dir", help="Destination directory for compiled DLL")
    args = parser.parse_args()
    build_plugin(opensim_dir=args.opensim_dir, output_dir=args.output_dir)


if __name__ == "__main__":
    main()
