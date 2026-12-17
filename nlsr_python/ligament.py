"""
nlsr_opensim.ligament
=====================
High-level Python wrapper for the NonLinearLigament (NLL) OpenSim component
introduced by Sikidar's NLSR plugin.

Provides create / read / update operations on NLL objects within an OpenSim
Model without requiring direct C++ API knowledge.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Dict, Any, Optional
from pathlib import Path


def _osim():
    try:
        import opensim as osim
        return osim
    except ImportError:
        raise ImportError(
            "OpenSim Python bindings are required. "
            "Install via: pip install opensim"
        )


@dataclass
class NLSRParams:
    """
    All mechanical parameters for a NonLinearLigament.

    Attributes
    ----------
    resting_length : float
        Natural (slack) length of the ligament in metres.
    pcsa_force : float
        Maximum isometric force that scales the force-length curve (N).
    eta : float
        Viscosity / damping coefficient (eta_a in the plugin).
    alpha : float
        Weibull shape parameter (alphaa_a).
    beta : float
        Weibull scale parameter (beta_a).
    k : float
        Spring stiffness constant (ka_a).
    area : float
        Physiological cross-sectional area in m² (areaa_a).
    max_strain : float
        Maximum engineering strain ε_max (dimensionless).
    """
    resting_length: float = 0.05
    pcsa_force: float = 500.0
    eta: float = 50.0
    alpha: float = 2.0
    beta: float = 0.05
    k: float = 300.0
    area: float = 1e-4
    max_strain: float = 0.15

    def to_dict(self) -> Dict[str, float]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "NLSRParams":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


class NLSRLigament:
    """
    Wrapper around the OpenSim ``NonLinearLigament`` (NLL) Force component.

    Create, configure, and attach NLL ligaments to an OpenSim Model without
    writing XML by hand.

    Examples
    --------
    >>> import opensim as osim
    >>> from nlsr_opensim import NLSRPlugin, NLSRLigament
    >>> from nlsr_opensim.ligament import NLSRParams
    >>>
    >>> NLSRPlugin.load('path/to/osimPlugin.dll')
    >>> model = osim.Model('my_model.osim')
    >>>
    >>> # Create a new NLL ligament
    >>> params = NLSRParams(resting_length=0.04, pcsa_force=400.0)
    >>> lig = NLSRLigament('aaUCL', params=params)
    >>> lig.add_path_point('humerus', [0.01, -0.02, 0.00])
    >>> lig.add_path_point('ulna',    [0.00, -0.03, 0.01])
    >>> lig.add_to_model(model)
    >>> model.finalizeConnections()
    """

    def __init__(self, name: str, params: Optional[NLSRParams] = None):
        """
        Parameters
        ----------
        name   : str  — unique name for this ligament in the model
        params : NLSRParams (optional, defaults used if not provided)
        """
        self.name = name
        self.params = params or NLSRParams()
        self._path_points: list = []   # list of (body_name, [x, y, z])
        self._osim_obj = None          # set after add_to_model() or from_model()

    # ------------------------------------------------------------------
    # Path point management
    # ------------------------------------------------------------------

    def add_path_point(self, body_name: str, location: list) -> "NLSRLigament":
        """
        Append a path point to the ligament's GeometryPath.

        Parameters
        ----------
        body_name : str    — name of the OpenSim Body this point attaches to
        location  : [x,y,z] — position in the body frame (metres)

        Returns
        -------
        self  (fluent API, so you can chain calls)
        """
        self._path_points.append((body_name, list(location)))
        return self

    # ------------------------------------------------------------------
    # Model integration
    # ------------------------------------------------------------------

    def add_to_model(self, model) -> "NLSRLigament":
        """
        Construct a NonLinearLigament object and add it to *model*.

        Parameters
        ----------
        model : opensim.Model

        Returns
        -------
        self
        """
        osim = _osim()
        if len(self._path_points) < 2:
            raise ValueError(
                f"Ligament '{self.name}' needs at least 2 path points before "
                "being added to a model."
            )

        nll = osim.NonLinearLigament()
        nll.setName(self.name)
        self._apply_params_to_obj(nll)

        gp = nll.updGeometryPath()
        for body_name, loc in self._path_points:
            body = model.getBodySet().get(body_name)
            pt = osim.PathPoint()
            pt.setLocation(osim.Vec3(loc[0], loc[1], loc[2]))
            pt.setBody(body)
            gp.getPathPointSet().adoptAndAppend(pt)

        model.addForce(nll)
        self._osim_obj = nll
        return self

    @classmethod
    def from_model(cls, model, ligament_name: str) -> "NLSRLigament":
        """
        Retrieve an existing NonLinearLigament from a model by name.

        Parameters
        ----------
        model          : opensim.Model (must be initialised)
        ligament_name  : str

        Returns
        -------
        NLSRLigament instance populated with current parameters

        Raises
        ------
        KeyError : if no force with that name exists in the model
        TypeError: if the named force is not a NonLinearLigament
        """
        osim = _osim()
        force_set = model.getForceSet()
        idx = force_set.getIndex(ligament_name)
        if idx < 0:
            raise KeyError(f"No force named '{ligament_name}' found in model.")
        force = force_set.get(idx)

        # Attempt downcast
        nll = osim.NonLinearLigament.safeDownCast(force)
        if nll is None:
            raise TypeError(
                f"'{ligament_name}' exists but is not a NonLinearLigament. "
                f"Got: {force.getConcreteClassName()}"
            )

        params = NLSRParams(
            resting_length=nll.getRestingLength(),
            pcsa_force=nll.getMaxIsometricForce(),
            eta=nll.getEtaA(),
            alpha=nll.getAlphaA(),
            beta=nll.getBetaA(),
            k=nll.getKaA(),
            area=nll.getAreaA(),
            max_strain=nll.getMaxStrain(),
        )
        instance = cls(ligament_name, params=params)
        instance._osim_obj = nll
        return instance

    # ------------------------------------------------------------------
    # Parameter access
    # ------------------------------------------------------------------

    def set_params(self, **kwargs) -> "NLSRLigament":
        """
        Update one or more parameters. Keyword arguments match NLSRParams fields.

        Examples
        --------
        >>> lig.set_params(resting_length=0.045, pcsa_force=350.0)
        """
        for key, value in kwargs.items():
            if not hasattr(self.params, key):
                raise AttributeError(f"Unknown NLSR parameter: '{key}'")
            setattr(self.params, key, float(value))

        # Push to live OpenSim object if already attached
        if self._osim_obj is not None:
            self._apply_params_to_obj(self._osim_obj)
        return self

    def get_params(self) -> Dict[str, float]:
        """Return current parameters as a plain dict."""
        return self.params.to_dict()

    def _apply_params_to_obj(self, nll_obj) -> None:
        """Write self.params into an OpenSim NonLinearLigament object."""
        p = self.params
        nll_obj.setRestingLength(p.resting_length)
        nll_obj.setMaxIsometricForce(p.pcsa_force)
        nll_obj.setEtaA(p.eta)
        nll_obj.setAlphaA(p.alpha)
        nll_obj.setBetaA(p.beta)
        nll_obj.setKaA(p.k)
        nll_obj.setAreaA(p.area)
        nll_obj.setMaxStrain(p.max_strain)

    # ------------------------------------------------------------------
    # Representation
    # ------------------------------------------------------------------

    def __repr__(self) -> str:
        p = self.params
        return (
            f"NLSRLigament(name='{self.name}', "
            f"L0={p.resting_length:.4f}m, F_max={p.pcsa_force:.1f}N, "
            f"α={p.alpha}, β={p.beta}, η={p.eta})"
        )
