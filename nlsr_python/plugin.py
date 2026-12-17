"""
nlsr_opensim.plugin
===================
Handles loading the compiled NLSR plugin DLL into OpenSim and verifying that
the NonLinearLigament class has been registered correctly.
"""

from __future__ import annotations
import os
import sys
from pathlib import Path
from typing import Optional

from nlsr_opensim.builder import (
    build_plugin,
    find_opensim_sdk,
    get_bundled_dll_path,
    _plugin_filename,
)


def _get_opensim():
    """Lazily import opensim with a friendly error if not installed."""
    try:
        import opensim as osim
        return osim
    except ImportError:
        raise ImportError(
            "OpenSim Python bindings are not installed or not on sys.path.\n"
            "Install them via:  pip install opensim\n"
            "Or add the OpenSim sdk/python directory to PYTHONPATH.\n"
            "Download OpenSim 4.0 from: https://simtk.org/projects/opensim"
        )


class NLSRPlugin:
    """
    Manages loading of Sikidar's NLSR plugin DLL into OpenSim.

    Usage
    -----
    >>> plugin = NLSRPlugin.load(r'C:/OpenSim/plugins/osimPlugin.dll')
    >>> plugin.check_registration()  # True if NonLinearLigament is registered
    """

    _loaded: bool = False
    _dll_path: str = ""

    def __init__(self, dll_path: str):
        self.dll_path = str(Path(dll_path).resolve())

    @classmethod
    def find_dll(cls, dll_path: Optional[str] = None) -> Optional[Path]:
        """
        Locate the compiled NLSR plugin DLL automatically.

        Search order:
          1. Explicit ``dll_path`` argument
          2. ``NLSR_PLUGIN_PATH`` environment variable
          3. Bundled ``nlsr_opensim/bin/osimPlugin.dll``
          4. OpenSim SDK ``plugins/`` directories
        """
        candidates = []
        if dll_path:
            candidates.append(Path(dll_path))

        env_path = os.environ.get("NLSR_PLUGIN_PATH")
        if env_path:
            candidates.append(Path(env_path))

        candidates.append(get_bundled_dll_path())

        sdk = find_opensim_sdk()
        if sdk:
            for name in (_plugin_filename(), "NLSR_Plugin.dll"):
                candidates.append(sdk / "plugins" / name)

        for cand in candidates:
            if cand and cand.exists() and cand.is_file():
                return cand.resolve()
        return None

    @classmethod
    def build(cls, opensim_dir: Optional[str] = None) -> Path:
        """Compile the bundled NLSR C++ source into ``nlsr_opensim/bin/``."""
        return build_plugin(opensim_dir=opensim_dir)

    @classmethod
    def load(cls, dll_path: Optional[str] = None, auto_build: bool = False) -> "NLSRPlugin":
        """
        Load the NLSR plugin DLL into the current OpenSim session.

        Parameters
        ----------
        dll_path : str, optional
            Path to the compiled NLSR plugin DLL. If omitted, automatically
            searches the bundled ``bin/`` directory, ``NLSR_PLUGIN_PATH``, and
            installed OpenSim ``plugins/`` folders.
        auto_build : bool
            If True and no DLL is found, attempt to compile the bundled C++
            source automatically using CMake + OpenSim SDK.

        Returns
        -------
        NLSRPlugin instance
        """
        osim = _get_opensim()
        path = cls.find_dll(dll_path)

        if path is None and auto_build and dll_path is None:
            path = cls.build()

        if path is None or not path.exists():
            hint = dll_path if dll_path else str(get_bundled_dll_path())
            raise FileNotFoundError(
                f"NLSR plugin DLL not found (checked {hint}).\n"
                "You have two zero-manual-install options:\n"
                "  1. Use plugin-free mode (no DLL needed): NLSRSimulation(model_path).run()\n"
                "  2. Or auto-build the DLL (if OpenSim 4.x SDK is installed): NLSRPlugin.build()"
            )

        try:
            osim.LoadOpenSimLibrary(str(path), True)
        except TypeError:
            osim.LoadOpenSimLibrary(str(path))
        except Exception as exc:
            raise RuntimeError(
                f"OpenSim failed to load plugin at {path}.\n"
                f"Original error: {exc}\n"
                "Use NLSRSimulation(model_path) in plugin-free mode if your "
                "OpenSim version differs from the DLL's OpenSim build."
            ) from exc

        instance = cls(str(path))
        cls._loaded = True
        cls._dll_path = str(path)
        print(f"[nlsr-opensim] Plugin loaded: {path.name}")
        return instance

    @staticmethod
    def check_registration() -> bool:
        """
        Verify that NonLinearLigament has been registered in OpenSim's object
        factory. Returns True if available, False otherwise.
        """
        osim = _get_opensim()
        obj_cls = getattr(osim, "OpenSimObject", None) or getattr(osim, "Object", None)
        if obj_cls is None:
            return False
        try:
            obj = obj_cls.newInstanceOfType("NonLinearLigament")
            return obj is not None
        except Exception:
            return False

    @staticmethod
    def setup_check(dll_path: str = None) -> None:
        """
        Print a human-readable diagnostic of the current NLSR setup.
        """
        osim = _get_opensim()
        found = NLSRPlugin.find_dll(dll_path)
        print("=" * 60)
        print("  NLSR OpenSim Plugin — Setup Diagnostic")
        print("=" * 60)
        print(f"  OpenSim version  : {osim.__version__}")
        print(f"  Python           : {sys.version.split()[0]}")
        registered = NLSRPlugin.check_registration()
        print(f"  NLL registered   : {'YES' if registered else 'NO  (native DLL not loaded)'}")
        print(f"  Plugin-free mode : AVAILABLE (works without DLL)")
        if found:
            print(f"  DLL found        : YES ({found})")
        else:
            print(f"  DLL found        : NO  (use plugin-free mode or NLSRPlugin.build())")
        print("=" * 60)
