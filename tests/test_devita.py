"""
Tests for nlsr_opensim.devita — pure Python Devita model.
Run with: pytest tests/test_devita.py -v
"""
import numpy as np
import pytest
from nlsr_opensim.devita import (
    devita_stress,
    build_force_length_curve,
    _weibull_kernel,
)


class TestWeibullKernel:
    def test_zero_at_zero_strain(self):
        val = _weibull_kernel(0.0, alpha=2.0, beta=0.05, eta=50.0,
                              epsilon=0.1, epsilondot=0.0, k=300.0)
        assert val == 0.0

    def test_positive_at_positive_strain(self):
        val = _weibull_kernel(0.05, alpha=2.0, beta=0.05, eta=50.0,
                              epsilon=0.1, epsilondot=0.0, k=300.0)
        assert val > 0

    def test_increases_with_epsilondot(self):
        v1 = _weibull_kernel(0.05, 2.0, 0.05, eta=50.0,
                             epsilon=0.1, epsilondot=0.0, k=300.0)
        v2 = _weibull_kernel(0.05, 2.0, 0.05, eta=50.0,
                             epsilon=0.1, epsilondot=1.0, k=300.0)
        assert v2 > v1


class TestDevitaStress:
    def test_zero_stress_at_zero_strain(self):
        sigma = devita_stress(alpha=2.0, beta=0.05, eta=50.0,
                              epsilon=0.0, epsilondot=0.0, k=300.0)
        assert sigma == 0.0

    def test_negative_strain_returns_zero(self):
        sigma = devita_stress(alpha=2.0, beta=0.05, eta=50.0,
                              epsilon=-0.1, epsilondot=0.0, k=300.0)
        assert sigma == 0.0

    def test_positive_stress_at_positive_strain(self):
        sigma = devita_stress(alpha=2.0, beta=0.05, eta=50.0,
                              epsilon=0.10, epsilondot=0.0, k=300.0)
        assert sigma > 0

    def test_strain_rate_increases_stress(self):
        """Higher strain rate should increase stress (viscoelastic effect)."""
        s_slow = devita_stress(2.0, 0.05, eta=50.0, epsilon=0.08,
                               epsilondot=0.0, k=300.0)
        s_fast = devita_stress(2.0, 0.05, eta=50.0, epsilon=0.08,
                               epsilondot=2.0, k=300.0)
        assert s_fast > s_slow

    def test_monotone_increasing_with_strain(self):
        """Stress should increase monotonically with strain (for ε̇=0)."""
        strains = np.linspace(0.01, 0.15, 10)
        stresses = [devita_stress(2.0, 0.05, 50.0, eps, 0.0, 300.0)
                    for eps in strains]
        assert all(stresses[i] <= stresses[i + 1] for i in range(len(stresses) - 1))

    def test_alpha_shape_effect(self):
        """Higher alpha (sharper Weibull) should produce different stress profile."""
        s1 = devita_stress(alpha=1.5, beta=0.05, eta=50.0,
                           epsilon=0.08, epsilondot=0.0, k=300.0)
        s2 = devita_stress(alpha=3.0, beta=0.05, eta=50.0,
                           epsilon=0.08, epsilondot=0.0, k=300.0)
        # They should be different (not testing direction, just that alpha matters)
        assert abs(s1 - s2) > 1e-10


class TestBuildForceLengthCurve:
    PARAMS = dict(
        alpha=2.0, beta=0.05, eta=50.0, k=300.0, max_strain=0.15,
        resting_length=0.04, pcsa_force=400.0, area=1.5e-4,
    )

    def test_returns_correct_length(self):
        lam, fm = build_force_length_curve(**self.PARAMS, n_points=99)
        assert len(lam) == 99
        assert len(fm) == 99

    def test_lambda_starts_at_one(self):
        lam, fm = build_force_length_curve(**self.PARAMS, n_points=99)
        assert abs(lam[0] - 1.0) < 1e-9    # ε=0 → λ=1

    def test_lambda_monotone_increasing(self):
        lam, fm = build_force_length_curve(**self.PARAMS, n_points=99)
        assert np.all(np.diff(lam) > 0)

    def test_force_multiplier_non_negative(self):
        lam, fm = build_force_length_curve(**self.PARAMS, n_points=99)
        assert np.all(fm >= 0)

    def test_higher_strain_rate_higher_force(self):
        """Force at a given λ should be higher with nonzero strain rate."""
        _, fm_slow = build_force_length_curve(**self.PARAMS, epsilondot=0.0, n_points=50)
        _, fm_fast = build_force_length_curve(**self.PARAMS, epsilondot=2.0, n_points=50)
        # Sum of forces should be greater under fast loading
        assert fm_fast.sum() > fm_slow.sum()

    def test_custom_n_points(self):
        lam, fm = build_force_length_curve(**self.PARAMS, n_points=50)
        assert len(lam) == 50
        assert len(fm) == 50
