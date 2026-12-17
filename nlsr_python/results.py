"""
nlsr_opensim.results
====================
Parse OpenSim Storage (.sto) files produced by the NLSR simulation pipeline
into pandas DataFrames for downstream analysis.
"""

from __future__ import annotations
import re
from pathlib import Path
from typing import Optional, List

import numpy as np
import pandas as pd


class NLSRResults:
    """
    Read and query an OpenSim Storage (.sto) file produced by NLSRSimulation.

    Supports both ForceReporter outputs (ligament tensions) and states outputs
    (joint angles, velocities).

    Parameters
    ----------
    sto_path : str — path to the .sto file

    Examples
    --------
    >>> from nlsr_opensim import NLSRResults
    >>> res = NLSRResults('results/simulation_forces.sto')
    >>> tension = res.get_tension('aaUCL')        # pd.Series, time-indexed
    >>> df = res.get_all_forces()                 # pd.DataFrame, all columns
    >>> strain_rate = res.get_strain_rate('aaUCL', resting_length=0.04)
    """

    def __init__(self, sto_path: str):
        self.sto_path = Path(sto_path).resolve()
        if not self.sto_path.exists():
            raise FileNotFoundError(f"STO file not found: {self.sto_path}")
        self._df: Optional[pd.DataFrame] = None
        self._header: dict = {}
        self._load()

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------

    def _load(self) -> None:
        """Parse the .sto file into a pandas DataFrame."""
        header = {}
        data_start = 0

        with open(self.sto_path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.readlines()

        # Read OpenSim header (key=value pairs before 'endheader')
        for i, line in enumerate(lines):
            line_s = line.strip()
            if line_s.lower() == "endheader":
                data_start = i + 1
                break
            if "=" in line_s:
                key, _, val = line_s.partition("=")
                header[key.strip()] = val.strip()

        self._header = header

        # Column names are the line immediately after 'endheader'
        if data_start >= len(lines):
            raise ValueError(f"No data found in {self.sto_path}")

        col_line = lines[data_start].strip()
        columns = re.split(r"\s+", col_line)
        data_start += 1

        # Parse numeric data
        rows = []
        for line in lines[data_start:]:
            line_s = line.strip()
            if not line_s or line_s.startswith("#"):
                continue
            try:
                rows.append([float(v) for v in re.split(r"\s+", line_s)])
            except ValueError:
                continue

        if not rows:
            raise ValueError(f"No numeric data rows found in {self.sto_path}")

        arr = np.array(rows)
        # Trim columns list to match data width
        ncols = arr.shape[1]
        columns = columns[:ncols]
        if len(columns) < ncols:
            columns += [f"col_{i}" for i in range(len(columns), ncols)]

        self._df = pd.DataFrame(arr, columns=columns)

        # Use 'time' as the index if present
        if "time" in self._df.columns:
            self._df = self._df.set_index("time")
            self._df.index.name = "time"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @property
    def columns(self) -> List[str]:
        """List of all column names in the storage file."""
        return list(self._df.columns)

    @property
    def time(self) -> np.ndarray:
        """Array of simulation time points (s)."""
        return self._df.index.values

    def get_all_forces(self) -> pd.DataFrame:
        """
        Return the full DataFrame of all forces over time.

        Returns
        -------
        pd.DataFrame  — index: time (s), columns: force names
        """
        return self._df.copy()

    def get_tension(self, ligament_name: str) -> pd.Series:
        """
        Extract the tension time series for a specific NonLinearLigament.

        The ForceReporter column is typically named exactly as the ligament
        force component (e.g. 'aaUCL' or 'aaUCL.tension').

        Parameters
        ----------
        ligament_name : str — name of the ligament as set in the model

        Returns
        -------
        pd.Series  — tension in Newtons, indexed by time (s)

        Raises
        ------
        KeyError : if no matching column is found
        """
        # Try exact match first, then partial match
        if ligament_name in self._df.columns:
            return self._df[ligament_name].rename(f"{ligament_name}_tension_N")

        # Try partial match (ForceReporter sometimes appends '.tension')
        matches = [c for c in self._df.columns if ligament_name in c]
        if len(matches) == 1:
            return self._df[matches[0]].rename(f"{ligament_name}_tension_N")
        if len(matches) > 1:
            # Prefer the one that ends with the name (not a suffix)
            exact = [c for c in matches if c == ligament_name or c.endswith(ligament_name)]
            if exact:
                return self._df[exact[0]].rename(f"{ligament_name}_tension_N")
            return self._df[matches[0]].rename(f"{ligament_name}_tension_N")

        raise KeyError(
            f"No column matching '{ligament_name}' found.\n"
            f"Available columns: {self.columns}"
        )

    def get_strain(self, ligament_name: str, resting_length: float) -> pd.Series:
        """
        Compute engineering strain ε = (L - L0) / L0 over time.

        Requires a 'length' column named '<ligament_name>.length' or similar
        in the storage file (available if a PathLengthProbe is attached).

        Parameters
        ----------
        ligament_name  : str
        resting_length : float — L0 in metres

        Returns
        -------
        pd.Series — strain (dimensionless), indexed by time
        """
        length = self._get_length_column(ligament_name)
        strain = (length - resting_length) / resting_length
        strain.name = f"{ligament_name}_strain"
        return strain

    def get_strain_rate(
        self, ligament_name: str, resting_length: float
    ) -> pd.Series:
        """
        Compute strain rate ε̇ = dε/dt via central finite differences.

        Parameters
        ----------
        ligament_name  : str
        resting_length : float — L0 in metres

        Returns
        -------
        pd.Series — strain rate (1/s), indexed by time
        """
        strain = self.get_strain(ligament_name, resting_length)
        dt = np.gradient(self._df.index.values)
        dstrain = np.gradient(strain.values, self._df.index.values)
        rate = pd.Series(dstrain, index=self._df.index, name=f"{ligament_name}_strain_rate_per_s")
        return rate

    def summary(self) -> pd.DataFrame:
        """
        Return a summary table: max/min/mean of every column.

        Returns
        -------
        pd.DataFrame — statistics
        """
        return self._df.describe().T[["mean", "min", "max", "std"]]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get_length_column(self, ligament_name: str) -> pd.Series:
        """Try to locate a path-length column for the ligament."""
        candidates = [
            ligament_name + ".length",
            ligament_name + "_length",
            ligament_name + ".path_length",
        ]
        for col in candidates:
            if col in self._df.columns:
                return self._df[col]
        partial = [c for c in self._df.columns if "length" in c.lower() and ligament_name in c]
        if partial:
            return self._df[partial[0]]
        raise KeyError(
            f"No length column found for '{ligament_name}'. "
            "Attach a PathLengthProbe to the model before simulating to get length data."
        )

    def __repr__(self) -> str:
        return (
            f"NLSRResults(file='{self.sto_path.name}', "
            f"t=[{self.time[0]:.3f}..{self.time[-1]:.3f}]s, "
            f"n_cols={len(self.columns)})"
        )
