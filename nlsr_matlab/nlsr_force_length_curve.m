function [lambda_vals, force_multiplier] = nlsr_force_length_curve(params, epsilondot, n_points)
% NLSR_FORCE_LENGTH_CURVE  Build the NLSR force-length curve (mirrors DevitaModel in C++).
%
%   [lambda_vals, force_multiplier] = nlsr_force_length_curve(params)
%   [lambda_vals, force_multiplier] = nlsr_force_length_curve(params, epsilondot)
%   [lambda_vals, force_multiplier] = nlsr_force_length_curve(params, epsilondot, n_points)
%
%   Builds the normalised force-length lookup table used internally by the NLSR
%   plugin at simulation time (mirrors DevitaModel() in NonLinearLigament.cpp).
%
%   Parameters
%   ----------
%   params     : struct with fields:
%                  .alpha          Weibull shape
%                  .beta           Weibull scale
%                  .eta            viscosity
%                  .k              stiffness constant
%                  .max_strain     maximum strain
%                  .resting_length (m)
%                  .pcsa_force     (N)
%                  .area           (m^2)
%   epsilondot : strain rate 1/s (default 0 = quasi-static)
%   n_points   : number of sample points (default 99, matching plugin)
%
%   Returns
%   -------
%   lambda_vals     : (n_points x 1) stretch ratio L/L0
%   force_multiplier: (n_points x 1) normalised force F/F_max
%
%   Example
%   -------
%       p.alpha=2; p.beta=0.05; p.eta=50; p.k=300;
%       p.max_strain=0.15; p.resting_length=0.04;
%       p.pcsa_force=400; p.area=1.5e-4;
%       [lam, fm] = nlsr_force_length_curve(p, 0.0);
%       plot(lam, fm);
%
%   See also: nlsr_devita_stress, nlsr_plot_curve

    if nargin < 2,  epsilondot = 0;   end
    if nargin < 3,  n_points   = 99;  end

    % Validate required params
    required = {'alpha','beta','eta','k','max_strain','resting_length','pcsa_force','area'};
    for i = 1:numel(required)
        if ~isfield(params, required{i})
            error('NLSR:MissingParam', 'params.%s is required.', required{i});
        end
    end

    % Strain points (0.00, 0.01, ..., matching C++ loop)
    epsilon_vals = (0:n_points-1) * 0.01;

    % Compute stress at each strain point
    stress_vals = zeros(n_points, 1);
    for i = 1:n_points
        stress_vals(i) = nlsr_devita_stress( ...
            params.alpha, params.beta, params.eta, ...
            epsilon_vals(i), epsilondot, params.k);
    end

    % Convert strain → stretch ratio λ (matches C++ lambda computation)
    %   lemda[i] = (100*length*(exp(ep[i])-1));
    %   lemda[i] = (lemda[i] + length*100) / (100*length);
    L0 = params.resting_length;
    lambda_vals = (L0 * 100 * (exp(epsilon_vals') - 1) + L0 * 100) ./ (100 * L0);

    % Normalised force multiplier (matches: A[i]*pcsa/pcsa_force)
    force_multiplier = stress_vals * params.area / params.pcsa_force;
end
