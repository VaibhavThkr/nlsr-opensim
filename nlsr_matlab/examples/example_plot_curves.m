% example_plot_curves.m
% ================================================================================
% NLSR Devita Force-Length Curve Visualisation — MATLAB
% No OpenSim installation required — pure MATLAB Devita model.
%
% Demonstrates:
%   1. Single curve at quasi-static loading
%   2. Multi-rate overlay at different strain rates
%   3. Parameter sensitivity sweep (alpha, beta, eta)
%
% Usage:
%   addpath('path/to/nlsr-opensim/nlsr_matlab');
%   example_plot_curves
% ================================================================================

clear; clc;
fprintf('=== NLSR Force-Length Curve Example (no OpenSim needed) ===\n\n');

% ── Parameters ────────────────────────────────────────────────────────────────
p.alpha          = 2.0;
p.beta           = 0.05;
p.eta            = 50.0;
p.k              = 300.0;
p.max_strain     = 0.15;
p.resting_length = 0.040;   % metres
p.pcsa_force     = 400.0;   % N
p.area           = 1.5e-4;  % m²

STRAIN_RATES = [0, 0.05, 0.1, 0.5, 1.0];  % 1/s
% ─────────────────────────────────────────────────────────────────────────────

%% 1. Quick scalar check
sigma = nlsr_devita_stress(p.alpha, p.beta, p.eta, 0.10, 0.5, p.k);
fprintf('Devita stress at ε=0.10, ε̇=0.5/s → σ = %.6f\n\n', sigma);

%% 2. Multi strain-rate plot
fprintf('Generating force-length curves at %d strain rates...\n', numel(STRAIN_RATES));
opt_plot.title    = 'NLSR Devita Force-Length Curves (Sikidar OpenSim 4.0)';
opt_plot.n_points = 99;
fig1 = nlsr_plot_curve(p, STRAIN_RATES, opt_plot);
saveas(fig1, 'devita_force_length.png');
fprintf('Saved: devita_force_length.png\n');

%% 3. Parameter sensitivity
fprintf('\nGenerating parameter sensitivity plots...\n');

sweeps = {
    'alpha', [1.5, 2.0, 2.5, 3.0], 'Weibull Shape \alpha';
    'beta',  [0.03, 0.05, 0.08, 0.12], 'Weibull Scale \beta';
    'eta',   [20, 50, 100, 200],   'Viscosity \eta';
    'k',     [100, 300, 600, 1000], 'Stiffness Constant k';
};

fig2 = figure('Name', 'NLSR Parameter Sensitivity', ...
              'Position', [50 50 1400 900], 'Color', [0.98 0.98 0.98]);
tiledlayout(2, 2, 'TileSpacing', 'compact', 'Padding', 'compact');

EPSDOT = 0.1;   % fixed strain rate for sensitivity

for s_idx = 1:size(sweeps, 1)
    param_name  = sweeps{s_idx, 1};
    param_vals  = sweeps{s_idx, 2};
    plot_label  = sweeps{s_idx, 3};

    nexttile;
    ax = gca;
    hold(ax, 'on');
    c_map = parula(numel(param_vals) + 2);
    c_map = c_map(2:end-1, :);

    for vi = 1:numel(param_vals)
        p_sweep = p;
        p_sweep.(param_name) = param_vals(vi);
        [lam, fm] = nlsr_force_length_curve(p_sweep, EPSDOT);
        plot(ax, lam, fm, 'LineWidth', 2, 'Color', c_map(vi,:), ...
             'DisplayName', sprintf('%s = %g', param_name, param_vals(vi)));
    end

    hold(ax, 'off');
    xlabel(ax, '\lambda = L / L_0', 'FontSize', 11);
    ylabel(ax, 'Norm. Force F / F_{max}', 'FontSize', 11);
    title(ax, plot_label, 'FontWeight', 'bold', 'FontSize', 12);
    legend(ax, 'Location', 'northwest', 'FontSize', 9);
    grid(ax, 'on');
    ax.GridLineStyle = '--';
    ax.GridAlpha = 0.4;
end

sgtitle(sprintf('Parameter Sensitivity (\\dot{\\epsilon} = %.1f s^{-1})', EPSDOT), ...
        'FontSize', 14, 'FontWeight', 'bold');

saveas(fig2, 'devita_sensitivity.png');
fprintf('Saved: devita_sensitivity.png\n');

%% 4. Strain-rate effect on peak force
fprintf('\nStrain rate vs. integrated (total) force:\n');
edot_range = linspace(0, 5, 50);
total_force = zeros(size(edot_range));
for ei = 1:numel(edot_range)
    [~, fm] = nlsr_force_length_curve(p, edot_range(ei));
    total_force(ei) = trapz(fm) * p.pcsa_force;
end

fig3 = figure('Name', 'Strain Rate Effect', 'Position', [100 100 700 420], ...
              'Color', [0.98 0.98 0.98]);
plot(edot_range, total_force, 'LineWidth', 2.5, 'Color', [0.2 0.47 0.9]);
xlabel('Strain rate \dot{\epsilon} (1/s)', 'FontSize', 12);
ylabel('Integrated force (N·\lambda)', 'FontSize', 12);
title('Strain Rate vs. Cumulative Ligament Loading', 'FontWeight', 'bold');
grid on; grid minor;
saveas(fig3, 'strain_rate_effect.png');
fprintf('Saved: strain_rate_effect.png\n');

fprintf('\nAll plots complete.\n');
