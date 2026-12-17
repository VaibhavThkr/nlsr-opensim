% example_basic.m
% ================================================================================
% Basic NLSR MATLAB API Usage
% Demonstrates: load plugin, open model, read/update parameters, save model.
%
% Usage: Run this script from MATLAB after adding nlsr_matlab/ to path:
%   addpath('path/to/nlsr-opensim/nlsr_matlab');
%   example_basic
% ================================================================================

clear; clc;
fprintf('=== NLSR Basic Usage Example ===\n\n');

% ── Configuration ────────────────────────────────────────────────────────────
PLUGIN_PATH = 'C:\OpenSim 4.0\plugins\osimPlugin.dll';  % adjust to your install
MODEL_PATH  = '..\models\elbow.osim';
OUTPUT_PATH = '..\models\elbow_updated.osim';
% ─────────────────────────────────────────────────────────────────────────────

%% 1. Load NLSR plugin
nlsr_load_plugin(PLUGIN_PATH);

%% 2. Load model
import org.opensim.modeling.*;
model = Model(MODEL_PATH);
fprintf('Model loaded: %s\n', MODEL_PATH);

%% 3. Read current parameters from an existing NLL ligament
fprintf('\n--- Reading current parameters for aaUCL ---\n');
p = nlsr_get_params(model, 'aaUCL');
fields = fieldnames(p);
for i = 1:numel(fields)
    fprintf('  %-20s = %g\n', fields{i}, p.(fields{i}));
end

%% 4. Update parameters
fprintf('\n--- Updating aaUCL parameters ---\n');
new_params.resting_length = 0.040;
new_params.pcsa_force     = 400.0;
new_params.eta            = 75.0;
new_params.alpha          = 2.0;
new_params.beta           = 0.05;
new_params.k              = 300.0;
new_params.area           = 1.5e-4;
new_params.max_strain     = 0.15;

nlsr_set_params(model, 'aaUCL', new_params);

%% 5. Verify update
p_updated = nlsr_get_params(model, 'aaUCL');
fprintf('  resting_length (updated): %.4f m\n', p_updated.resting_length);
fprintf('  pcsa_force     (updated): %.1f N\n',  p_updated.pcsa_force);

%% 6. Save updated model
model.printToXML(OUTPUT_PATH);
fprintf('\nModel saved: %s\n', OUTPUT_PATH);
fprintf('\nDone.\n');
