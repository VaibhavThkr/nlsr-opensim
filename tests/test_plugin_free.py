"""
Tests for plugin-free NLSR simulation, XML parsing/updating, and builder.
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import pytest

from nlsr_opensim import (
    NLSRSimulation,
    NLSRResults,
    parse_nlsr_ligaments_from_osim,
    update_nlsr_params_in_osim,
    convert_osim_to_plugin_free,
)
from nlsr_opensim.builder import CPP_SRC_DIR


SAMPLE_OSIM = """<?xml version="1.0" encoding="UTF-8" ?>
<OpenSimDocument Version="40000">
    <Model name="test_nlsr_model">
        <gravity>0 -9.80665 0</gravity>
        <BodySet name="bodyset">
            <objects>
                <Body name="block">
                    <mass>1.0</mass>
                    <mass_center>0 0 0</mass_center>
                    <inertia>0.01 0.01 0.01 0 0 0</inertia>
                </Body>
            </objects>
        </BodySet>
        <JointSet name="jointset">
            <objects>
                <SliderJoint name="slider">
                    <coordinates>
                        <Coordinate name="tx">
                            <default_value>0.045</default_value>
                        </Coordinate>
                    </coordinates>
                    <frames>
                        <PhysicalOffsetFrame name="ground_offset">
                            <socket_parent>/ground</socket_parent>
                        </PhysicalOffsetFrame>
                        <PhysicalOffsetFrame name="block_offset">
                            <socket_parent>/bodyset/block</socket_parent>
                        </PhysicalOffsetFrame>
                    </frames>
                    <socket_parent_frame>ground_offset</socket_parent_frame>
                    <socket_child_frame>block_offset</socket_child_frame>
                </SliderJoint>
            </objects>
        </JointSet>
        <ForceSet name="forceset">
            <objects>
                <NonLinearLigament name="aaUCL">
                    <appliesForce>true</appliesForce>
                    <GeometryPath name="geometrypath">
                        <PathPointSet>
                            <objects>
                                <PathPoint name="p1">
                                    <socket_parent_frame>/ground</socket_parent_frame>
                                    <location>0 0 0</location>
                                </PathPoint>
                                <PathPoint name="p2">
                                    <socket_parent_frame>/bodyset/block</socket_parent_frame>
                                    <location>0 0 0</location>
                                </PathPoint>
                            </objects>
                        </PathPointSet>
                    </GeometryPath>
                    <resting_length>0.04</resting_length>
                    <pcsa_force>400.0</pcsa_force>
                    <eta_a>50.0</eta_a>
                    <alphaa_a>2.0</alphaa_a>
                    <beta_a>0.05</beta_a>
                    <ka_a>300.0</ka_a>
                    <areaa_a>0.00015</areaa_a>
                    <max_strain>0.15</max_strain>
                </NonLinearLigament>
            </objects>
        </ForceSet>
    </Model>
</OpenSimDocument>
"""


def test_cpp_source_is_bundled():
    assert CPP_SRC_DIR.exists()
    for fname in (
        "CMakeLists.txt",
        "NonLinearLigament.cpp",
        "NonLinearLigament.h",
        "RegisterTypes_osimPlugin.cpp",
        "RegisterTypes_osimPlugin.h",
        "osimPluginDLL.h",
    ):
        assert (CPP_SRC_DIR / fname).exists()


def test_parse_and_update_osim_xml(tmp_path: Path):
    osim_path = tmp_path / "model.osim"
    osim_path.write_text(SAMPLE_OSIM, encoding="utf-8")

    specs = parse_nlsr_ligaments_from_osim(osim_path)
    assert "aaUCL" in specs
    assert specs["aaUCL"].params.resting_length == pytest.approx(0.04)
    assert specs["aaUCL"].params.eta == pytest.approx(50.0)
    assert specs["aaUCL"].params.alpha == pytest.approx(2.0)

    updated_path = tmp_path / "model_updated.osim"
    update_nlsr_params_in_osim(
        osim_path, "aaUCL", {"resting_length": 0.042, "eta": 80.0}, updated_path
    )
    specs2 = parse_nlsr_ligaments_from_osim(updated_path)
    assert specs2["aaUCL"].params.resting_length == pytest.approx(0.042)
    assert specs2["aaUCL"].params.eta == pytest.approx(80.0)


def test_convert_to_plugin_free(tmp_path: Path):
    osim_path = tmp_path / "model.osim"
    osim_path.write_text(SAMPLE_OSIM, encoding="utf-8")

    pf_path = tmp_path / "model_pf.osim"
    _, specs = convert_osim_to_plugin_free(osim_path, pf_path)
    assert "aaUCL" in specs

    tree = ET.parse(str(pf_path))
    root = tree.getroot()
    assert len(list(root.iter("NonLinearLigament"))) == 0
    pas = list(root.iter("PathActuator"))
    assert len(pas) == 1
    assert pas[0].attrib["name"] == "aaUCL"


def test_end_to_end_plugin_free_simulation(tmp_path: Path):
    pytest.importorskip("opensim")
    osim_path = tmp_path / "model.osim"
    osim_path.write_text(SAMPLE_OSIM, encoding="utf-8")

    out_dir = tmp_path / "results"
    sim = NLSRSimulation(str(osim_path))  # No plugin_path! Auto plugin-free
    sim.configure(final_time=0.05, step_size=0.005, output_dir=str(out_dir), output_prefix="test")
    res = sim.run()

    assert Path(res.forces_sto).exists()
    assert Path(res.states_sto).exists()

    parsed = NLSRResults(res.forces_sto)
    tension = parsed.get_tension("aaUCL")
    assert len(tension) > 5
    # Initial displacement is 0.045 m > resting_length 0.04 m -> positive tension!
    assert float(tension.iloc[0]) > 0.0


def test_prescribed_motion_analysis(tmp_path: Path):
    pytest.importorskip("opensim")
    osim_path = tmp_path / "model.osim"
    osim_path.write_text(SAMPLE_OSIM, encoding="utf-8")

    mot_path = tmp_path / "motion.mot"
    mot_path.write_text(
        "Coordinates\n"
        "version=1\n"
        "nRows=7\n"
        "nColumns=2\n"
        "inDegrees=no\n"
        "endheader\n"
        "time\ttx\n"
        "0.00\t0.042\n"
        "0.01\t0.044\n"
        "0.02\t0.046\n"
        "0.03\t0.048\n"
        "0.04\t0.050\n"
        "0.05\t0.052\n"
        "0.06\t0.054\n",
        encoding="utf-8",
    )

    out_dir = tmp_path / "analysis_out"
    res = (
        NLSRSimulation(str(osim_path))
        .configure(
            initial_time=0.0,
            final_time=0.06,
            motion_file=str(mot_path),
            output_dir=str(out_dir),
            output_prefix="prescribed",
            cpp_compat=False,
        )
        .run()
    )
    assert Path(res.forces_sto).exists()
    tension = NLSRResults(res.forces_sto).get_tension("aaUCL")
    assert len(tension) == 7
    assert float(tension.iloc[-1]) > float(tension.iloc[0]) > 0.0

    # Verify cpp_compat=True (the default) shifts the curve lower than exact De Vita
    res_cp = (
        NLSRSimulation(str(osim_path))
        .configure(
            initial_time=0.0,
            final_time=0.06,
            motion_file=str(mot_path),
            output_dir=str(out_dir),
            output_prefix="prescribed_cp",
            cpp_compat=True,
        )
        .run()
    )
    t_cp = NLSRResults(res_cp.forces_sto).get_tension("aaUCL")
    assert float(t_cp.iloc[-1]) < float(tension.iloc[-1])
