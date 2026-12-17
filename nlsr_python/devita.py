"""
nlsr_opensim.devita
===================
Pure-Python re-implementation of the Devita constitutive model for dense connective
tissues, ported from the MATLAB-generated C++ code embedded in Sikidar's
NonLinearLigament.cpp (OpenSim 4.0 version).

The Devita model computes instantaneous ligament stress as a function of strain and
strain rate using a Weibull-distributed kernel integral:

    sigma(epsilon, epsilondot) = pcsa * integral_0^epsilon [
        alpha * beta^(-alpha) * x^(alpha-1) * exp(-(x/beta)^alpha)
        * (k*(epsilon - x) + eta*epsilondot)
    ] dx

References
----------
Sikidar, A. et al. (2020). PLOS ONE. NLSR plugin for OpenSim.
DeVita, P. & Skelly, W. A. (1992). Effect of landing stiffness on joint kinematics
    and energetics in the lower extremity.
"""

from __future__ import annotations
import numpy as np
from scipy.integrate import quad
from typing import Tuple, Optional
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker


# ---------------------------------------------------------------------------
# Core Devita scalar model
# ---------------------------------------------------------------------------

def _weibull_kernel(x: float, alpha: float, beta: float, eta: float,
                    epsilon: float, epsilondot: float, k: float) -> float:
    """
    The integrand of the Devita stress integral at a single strain point x.

    Parameters
    ----------
    x          : integration variable (strain, 0..epsilon)
    alpha      : Weibull shape parameter
    beta       : Weibull scale parameter
    eta        : viscosity / damping coefficient
    epsilon    : current ligament strain
    epsilondot : strain rate (dl/dt / l0)
    k          : spring stiffness constant

    Returns
    -------
    float : integrand value at x
    """
    if x <= 0:
        return 0.0
    term_dist = alpha * (beta ** -alpha) * (x ** (alpha - 1.0)) * np.exp(-((x / beta) ** alpha))
    term_mech = k * (epsilon - x) + eta * epsilondot
    return term_dist * term_mech


def devita_stress(alpha: float, beta: float, eta: float,
                  epsilon: float, epsilondot: float, k: float,
                  limit: Optional[float] = None) -> float:
    """
    Compute normalised Devita ligament stress for a given strain and strain rate.

    Parameters
    ----------
    alpha      : Weibull shape parameter (dimensionless, typically 1.5–3.0)
    beta       : Weibull scale parameter (dimensionless, typically 0.03–0.15)
    eta        : viscosity coefficient (Pa·s / Pa = s)
    epsilon    : current engineering strain  (L - L0) / L0  [dimensionless]
    epsilondot : strain rate  dε/dt  [1/s]
    k          : stiffness spring constant [Pa or N/m² depending on normalisation]
    limit      : upper integration limit override. Defaults to epsilon.

    Returns
    -------
    float : normalised stress (multiply by pcsa_force / area to get force in N)

    Examples
    --------
    >>> from nlsr_opensim.devita import devita_stress
    >>> sigma = devita_stress(alpha=2.0, beta=0.05, eta=100.0,
    ...                       epsilon=0.10, epsilondot=0.5, k=500.0)
    """
    if epsilon <= 0:
        return 0.0
    upper = limit if limit is not None else epsilon
    result, _ = quad(
        _weibull_kernel, 0.0, upper,
        args=(alpha, beta, eta, epsilon, epsilondot, k),
        limit=200, epsabs=1e-10, epsrel=1e-8,
    )
    return max(result, 0.0)


# ---------------------------------------------------------------------------
# Force-length curve builder  (matches DevitaModel() in the C++ plugin)
# ---------------------------------------------------------------------------

def build_force_length_curve(
    alpha: float,
    beta: float,
    eta: float,
    k: float,
    max_strain: float,
    resting_length: float,
    pcsa_force: float,
    area: float,
    epsilondot: float = 0.0,
    n_points: int = 99,
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Build the normalised force-length lookup curve used by the NLSR plugin at
    simulation time (mirrors DevitaModel() in NonLinearLigament.cpp).

    The plugin internally samples 99 strain points from 0 to max_strain in
    steps of 0.01, converts to λ = L/L0 (stretch ratio), and produces
    normalised force multipliers F/F_max.

    Parameters
    ----------
    alpha          : Weibull shape parameter
    beta           : Weibull scale parameter
    eta            : viscosity coefficient
    k              : stiffness constant
    max_strain     : maximum strain (ε_max, dimensionless)
    resting_length : L0 in metres
    pcsa_force     : maximum isometric force (N) — used for normalisation
    area           : ligament cross-sectional area (m²)
    epsilondot     : strain rate (1/s), default = 0 (quasi-static)
    n_points       : number of curve points (default 99, matching plugin)

    Returns
    -------
    lambda_vals     : np.ndarray, shape (n_points,) — stretch ratio L/L0
    force_multiplier: np.ndarray, shape (n_points,) — normalised force F/F_max
    """
    epsilon_vals = np.arange(n_points) * 0.01          # 0.00, 0.01, ... 0.98
    stress_vals = np.array([
        devita_stress(alpha, beta, eta, eps, epsilondot, k)
        for eps in epsilon_vals
    ])

    # Convert strain → stretch ratio λ = (100*L0*(exp(ε)-1)) / (100*L0) + 1
    #   (mirrors the C++ loop: lemda[i] = (100*length*(exp(ep[i])-1)); then
    #    lemda[i] = (lemda[i] + length*100) / (100*length))
    lambda_vals = (resting_length * 100.0 * (np.exp(epsilon_vals) - 1.0) + resting_length * 100.0) / (100.0 * resting_length)

    # Normalised force multiplier (matches plugin: A[i]*pcsa/pcsa_force)
    force_multiplier = stress_vals * area / pcsa_force

    return lambda_vals, force_multiplier


# ---------------------------------------------------------------------------
# Plotting utility
# ---------------------------------------------------------------------------

def plot_force_length_curves(
    alpha: float,
    beta: float,
    eta: float,
    k: float,
    max_strain: float,
    resting_length: float,
    pcsa_force: float,
    area: float,
    strain_rates: list = None,
    title: str = "NLSR Devita Force-Length Curves",
    ax=None,
) -> plt.Figure:
    """
    Plot force-length curves for multiple strain rates on a single axes.

    Parameters
    ----------
    strain_rates : list of float, strain rates in 1/s to plot.
                   Default: [0.0, 0.1, 0.5, 1.0]
    ax           : existing matplotlib Axes to draw on. If None, a new figure
                   is created.

    Returns
    -------
    matplotlib.figure.Figure
    """
    if strain_rates is None:
        strain_rates = [0.0, 0.1, 0.5, 1.0]

    if ax is None:
        fig, ax = plt.subplots(figsize=(8, 5))
    else:
        fig = ax.get_figure()

    colors = plt.cm.viridis(np.linspace(0.15, 0.9, len(strain_rates)))

    for edot, color in zip(strain_rates, colors):
        lam, fm = build_force_length_curve(
            alpha, beta, eta, k, max_strain,
            resting_length, pcsa_force, area,
            epsilondot=edot,
        )
        ax.plot(lam, fm, color=color, linewidth=2,
                label=f"ε̇ = {edot:.2f} s⁻¹")

    ax.set_xlabel("Stretch ratio λ = L / L₀", fontsize=12)
    ax.set_ylabel("Normalised force F / F_max", fontsize=12)
    ax.set_title(title, fontsize=13, fontweight="bold")
    ax.legend(title="Strain rate", fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.xaxis.set_minor_locator(ticker.AutoMinorLocator())
    ax.yaxis.set_minor_locator(ticker.AutoMinorLocator())
    fig.tight_layout()
    return fig
