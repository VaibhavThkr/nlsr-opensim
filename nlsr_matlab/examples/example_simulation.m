% example_simulation.m
% ================================================================================
% NLSR Full Simulation Pipeline — MATLAB
% Demonstrates: configure simulation, run, read .sto results, plot tension.
%
% Usage:
%   addpath('path/to/nlsr-opensim/nlsr_matlab');
%   example_simulation
% ================================================================================

clear; clc;
fprintf('=== NLSR Simulation Example ===\n\n');

% ── Configuration ────────────────────────────────────────────────────────────
PLUGIN_PATH  = '';                       % '' = auto-detect or run plugin-free
MODEL_PATH   = '..\models\elbow.osim';
OUTPUT_DIR   = '..\results\elbow_sim';
OUTPUT_PFX   = 'elbow';

LIGAMENTS    = {'aaUCL', 'paUCL', 'caUCL'};
REST_LENGTHS = [0.040,   0.035,   0.030];   % metres (L0 for each ligament)
FINAL_TIME   = 2.0;   % seconds
% ─────────────────────────────────────────────────────────────────────────────

%% 1. Run simulation
opt.initial_time        = 0.0;
opt.final_time          = FINAL_TIME;
opt.step_size           = 0.0005;
opt.output_dir          = OUTPUT_DIR;
opt.output_prefix       = OUTPUT_PFX;
opt.integrator_accuracy = 1e-5;
opt.report_forces       = true;
opt.report_states       = true;

results = nlsr_run_simulation(MODEL_PATH, PLUGIN_PATH, opt);

fprintf('\nSimulation complete in %.2f s\n', results.elapsed_s);
fprintf('  Forces STO: %s\n', results.forces_sto);
fprintf('  States STO: %s\n', results.states_sto);

%% 2. Read force results
T = nlsr_read_sto(results.forces_sto);
fprintf('\nForce table size: %d rows x %d cols\n', height(T), width(T));
fprintf('Columns: %s\n', strjoin(T.Properties.VariableNames(1:min(6,end)), ', '));

%% 3. Plot tension for each ligament
fig = figure('Name', 'NLSR Ligament Tensions', ...
             'Position', [50 50 1200 800], 'Color', [0.97 0.97 0.97]);
n = numel(LIGAMENTS);
tiledlayout(n, 2, 'TileSpacing', 'compact', 'Padding', 'compact');

colors_t = [0.129, 0.588, 0.953;   % blue
            0.957, 0.263, 0.212;   % red
            0.298, 0.686, 0.314];  % green

for i = 1:n
    lig = LIGAMENTS{i};

    % --- Tension ---
    nexttile;
    try
        [t, tension] = nlsr_get_tension(results.forces_sto, lig);
        plot(t, tension, 'Color', colors_t(i,:), 'LineWidth', 2);
        title(sprintf('%s — Tension (N)', lig), 'FontWeight', 'bold');
        xlabel('Time (s)'); ylabel('Tension (N)');
        grid on; grid minor;
        fprintf('  %s: peak = %.1f N\n', lig, max(tension));
    catch ME
        text(0.5, 0.5, sprintf('No data: %s', ME.message), ...
             'HorizontalAlignment', 'center', 'Units', 'normalized', 'Color', [0.5 0.5 0.5]);
        title(sprintf('%s — Tension (N/A)', lig));
    end

    % --- Force-Length curve preview ---
    nexttile;
    try
        p = nlsr_get_params(org.opensim.modeling.Model(MODEL_PATH), lig);
        p.resting_length = REST_LENGTHS(i);
        [lam, fm] = nlsr_force_length_curve(p, 0.0);
        plot(lam, fm, 'Color', colors_t(i,:), 'LineWidth', 2);
        title(sprintf('%s — F-L Curve (quasi-static)', lig), 'FontWeight', 'bold');
        xlabel('\lambda = L/L_0'); ylabel('Norm. Force');
        grid on; grid minor;
    catch
        axis off;
        text(0.5, 0.5, 'Load model first', 'HorizontalAlignment', 'center', ...
             'Units', 'normalized', 'Color', [0.5 0.5 0.5]);
    end
end

sgtitle('NLSR Ligament Analysis', 'FontSize', 14, 'FontWeight', 'bold');

% Save figure
if ~exist(OUTPUT_DIR, 'dir'), mkdir(OUTPUT_DIR); end
saveas(fig, fullfile(OUTPUT_DIR, 'tension_results.png'));
fprintf('\nFigure saved: %s\n', fullfile(OUTPUT_DIR, 'tension_results.png'));

%% 4. Print summary statistics
fprintf('\n--- Summary (Forces STO) ---\n');
numeric_cols = varfun(@isnumeric, T, 'OutputFormat', 'uniform');
T_num = T(:, numeric_cols);
for c = 1:width(T_num)
    col = T_num.Properties.VariableNames{c};
    vals = T_num.(col);
    if any(abs(vals) > 1e-10)
        fprintf('  %-30s  mean=%8.2f  max=%8.2f  min=%8.2f N\n', ...
                col, mean(vals), max(vals), min(vals));
    end
end
fprintf('\nDone.\n');
