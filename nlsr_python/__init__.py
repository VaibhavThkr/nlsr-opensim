"""
nlsr_opensim — Python API for Sikidar's NLSR (Non-Linear Strain Rate) OpenSim Plugin
======================================================================================

Quick start
-----------
>>> from nlsr_opensim import NLSRPlugin, NLSRLigament, NLSRSimulation, NLSRResults
>>> from nlsr_opensim.devita import build_force_length_curve

Load the plugin, set up a model, run a simulation, and get results in one clean pipeline.
"""

from nlsr_opensim.plugin import NLSRPlugin
from nlsr_opensim.ligament import NLSRLigament, NLSRParams
from nlsr_opensim.simulation import NLSRSimulation
from nlsr_opensim.results import NLSRResults
from nlsr_opensim.devita import devita_stress, build_force_length_curve
from nlsr_opensim.batch import batch_update_models, batch_run_simulations
from nlsr_opensim.builder import build_plugin
from nlsr_opensim.plugin_free import (
    convert_osim_to_plugin_free,
    parse_nlsr_ligaments_from_osim,
    update_nlsr_params_in_osim,
)

__version__ = "1.0.0"
__author__ = "NLSR API — based on Sikidar NLSR plugin for OpenSim 4.0"

__all__ = [
    "NLSRPlugin",
    "NLSRLigament",
    "NLSRParams",
    "NLSRSimulation",
    "NLSRResults",
    "devita_stress",
    "build_force_length_curve",
    "batch_update_models",
    "batch_run_simulations",
    "build_plugin",
    "convert_osim_to_plugin_free",
    "parse_nlsr_ligaments_from_osim",
    "update_nlsr_params_in_osim",
]
