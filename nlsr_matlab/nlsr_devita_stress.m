function sigma = nlsr_devita_stress(alpha, beta, eta, epsilon, epsilondot, k)
% NLSR_DEVITA_STRESS  Compute normalised Devita ligament stress (scalar).
%
%   sigma = nlsr_devita_stress(alpha, beta, eta, epsilon, epsilondot, k)
%
%   Evaluates the Devita constitutive model integral:
%
%     sigma = integral_0^epsilon [
%         alpha * beta^(-alpha) * x^(alpha-1) * exp(-(x/beta)^alpha)
%         * (k*(epsilon - x) + eta*epsilondot)
%     ] dx
%
%   This is a pure-MATLAB implementation matching the MATLAB-generated C++ code
%   embedded in NonLinearLigament.cpp (Sikidar NLSR plugin).
%
%   Parameters
%   ----------
%   alpha      : Weibull shape parameter       (typically 1.5 – 3.0)
%   beta       : Weibull scale parameter       (typically 0.03 – 0.15)
%   eta        : viscosity/damping coefficient
%   epsilon    : current engineering strain    (L-L0)/L0   [dimensionless]
%   epsilondot : strain rate  dε/dt            [1/s]
%   k          : spring stiffness constant
%
%   Returns
%   -------
%   sigma : normalised stress (multiply by area/pcsa_force for dimensionless
%           force multiplier, or by area for force in N if k has right units)
%
%   Example
%   -------
%       sigma = nlsr_devita_stress(2.0, 0.05, 50.0, 0.10, 0.5, 300.0);
%
%   See also: nlsr_force_length_curve, nlsr_plot_curve

    if epsilon <= 0
        sigma = 0;
        return;
    end

    % Define the integrand as an anonymous function
    integrand = @(x) alpha .* beta.^(-alpha) .* x.^(alpha-1) .* ...
                     exp(-(x./beta).^alpha) .* ...
                     (k .* (epsilon - x) + eta .* epsilondot);

    % Integrate from 0 to epsilon using MATLAB's adaptive quadrature
    sigma = max(0, integral(integrand, 0, epsilon, ...
                            'AbsTol', 1e-10, 'RelTol', 1e-8));
end
