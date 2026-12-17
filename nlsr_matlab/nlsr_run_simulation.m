function results = nlsr_run_simulation(modelPath, dllPath, options)
% NLSR_RUN_SIMULATION  Run a forward simulation with NLSR ligaments and save .sto files.
%
%   results = nlsr_run_simulation(modelPath)
%   results = nlsr_run_simulation(modelPath, dllPath)
%   results = nlsr_run_simulation(modelPath, dllPath, options)
%
%   If dllPath is omitted or empty (''), and no bundled osimPlugin.dll is found,
%   runs automatically in PLUGIN-FREE mode using PathActuator + nlsr_devita_stress
%   (no C++ compilation or OpenSim plugin installation required).
%
%   Parameters
%   ----------
%   modelPath : char — path to the .osim model file
%   dllPath   : char (optional) — path to osimPlugin.dll, or '' for auto/plugin-free
%   options   : struct (optional) with fields:
%                 .initial_time        (default 0.0, seconds)
%                 .final_time          (default 1.0, seconds)
%                 .step_size           (default 0.0005, s — plugin-free mode)
%                 .integrator_accuracy (default 1e-5)
%                 .output_dir          (default './nlsr_results')
%                 .output_prefix       (default 'simulation')
%                 .report_forces       (default true)
%                 .report_states       (default true)
%                 .mode                ('auto' | 'native' | 'plugin_free')
%                 .cpp_compat          (default true: reproduce the native plugin's
%                                      0.01 strain shift; false = unshifted De Vita law)

    import org.opensim.modeling.*;

    if nargin < 2, dllPath = ''; end
    if nargin < 3, options = struct(); end
    if isstruct(dllPath) && nargin == 2
        options = dllPath;
        dllPath = '';
    end

    initial_time        = getopt(options, 'initial_time',        0.0);
    final_time          = getopt(options, 'final_time',          1.0);
    step_size           = getopt(options, 'step_size',           0.0005);
    integrator_accuracy = getopt(options, 'integrator_accuracy', 1e-5);
    output_dir          = getopt(options, 'output_dir',          fullfile(pwd, 'nlsr_results'));
    output_prefix       = getopt(options, 'output_prefix',       'simulation');
    report_forces       = getopt(options, 'report_forces',       true);
    report_states       = getopt(options, 'report_states',       true);
    mode                = getopt(options, 'mode',                'auto');
    cpp_compat          = getopt(options, 'cpp_compat',          true);

    if ~isfile(modelPath)
        error('NLSR:FileNotFound', 'Model file not found: %s', modelPath);
    end
    if ~exist(output_dir, 'dir'), mkdir(output_dir); end

    use_native = false;
    if strcmpi(mode, 'native')
        use_native = nlsr_load_plugin(dllPath);
        if ~use_native
            error('NLSR:NativeUnavailable', 'Native mode requested but plugin DLL failed to load.');
        end
    elseif strcmpi(mode, 'auto')
        use_native = nlsr_load_plugin(dllPath);
    end

    if use_native
        results = run_native(modelPath, initial_time, final_time, ...
            integrator_accuracy, output_dir, output_prefix, report_forces, report_states);
    else
        results = run_plugin_free(modelPath, initial_time, final_time, step_size, ...
            integrator_accuracy, output_dir, output_prefix, report_forces, report_states, cpp_compat);
    end
end


function results = run_native(modelPath, initial_time, final_time, ...
    integrator_accuracy, output_dir, output_prefix, report_forces, report_states)
    import org.opensim.modeling.*;

    fprintf('[NLSR] Running in native DLL mode: %s\n', modelPath);
    model = Model(modelPath);
    model.setUseVisualizer(false);

    forces_path = '';
    if report_forces
        forceReporter = ForceReporter(model);
        forceReporter.setName('ForceReporter');
        model.addAnalysis(forceReporter);
    end

    state = model.initSystem();
    model.equilibrateMuscles(state);

    manager = Manager(model);
    manager.setIntegratorAccuracy(integrator_accuracy);
    state.setTime(initial_time);
    manager.initialize(state);

    t_start = tic;
    manager.integrate(final_time);
    elapsed = toc(t_start);

    states_path = '';
    if report_states
        states_path = fullfile(output_dir, [output_prefix '_states.sto']);
        try
            sto = manager.getStateStorage();
        catch
            sto = manager.getStatesStorage();
        end
        sto.print(states_path);
    end
    if report_forces
        forces_path = fullfile(output_dir, [output_prefix '_forces.sto']);
        forceReporter.getForceStorage().print(forces_path);
    end

    results.forces_sto = forces_path;
    results.states_sto = states_path;
    results.model_path = modelPath;
    results.elapsed_s  = elapsed;
end


function results = run_plugin_free(modelPath, initial_time, final_time, step_size, ...
    integrator_accuracy, output_dir, output_prefix, report_forces, report_states, cpp_compat)
    if nargin < 10, cpp_compat = true; end
    import org.opensim.modeling.*;

    fprintf('[NLSR] Running in plugin-free mode (no DLL required): %s\n', modelPath);
    tmpOsim = [tempname '.osim'];
    specs = convert_osim_xml(modelPath, tmpOsim);
    [specs.cpp_compat] = deal(logical(cpp_compat));
    cleanupObj = onCleanup(@() delete_if_exists(tmpOsim)); %#ok<NASGU>

    model = Model(tmpOsim);
    model.setUseVisualizer(false);
    state = model.initSystem();
    state.setTime(initial_time);

    forceSet = model.getForceSet();
    nLig = numel(specs);
    actuators = cell(1, nLig);
    activeIdx = false(1, nLig);
    for i = 1:nLig
        if specs(i).applies_force && forceSet.contains(specs(i).name)
            pa = PathActuator.safeDownCast(forceSet.get(specs(i).name));
            if ~isempty(pa)
                pa.overrideActuation(state, true);
                actuators{i} = pa;
                activeIdx(i) = true;
            end
        end
    end
    specs = specs(activeIdx);
    actuators = actuators(activeIdx);
    nActive = numel(specs);

    manager = Manager(model);
    manager.setIntegratorAccuracy(integrator_accuracy);
    manager.initialize(state);

    nSteps = max(1, ceil((final_time - initial_time) / step_size)) + 1;
    times = zeros(nSteps, 1);
    forces = zeros(nSteps, nActive);

    t_start = tic;
    rowIdx = 1;
    [times(rowIdx), forces(rowIdx, :)] = eval_and_apply(model, state, actuators, specs);

    t_cur = initial_time;
    while t_cur < final_time - 1e-12
        t_next = min(t_cur + step_size, final_time);
        state = manager.integrate(t_next);
        rowIdx = rowIdx + 1;
        [times(rowIdx), forces(rowIdx, :)] = eval_and_apply(model, state, actuators, specs);
        t_cur = t_next;
    end
    elapsed = toc(t_start);

    times = times(1:rowIdx);
    forces = forces(1:rowIdx, :);

    forces_path = '';
    if report_forces
        forces_path = fullfile(output_dir, [output_prefix '_forces.sto']);
        ligNames = arrayfun(@(s) s.name, specs, 'UniformOutput', false);
        write_forces_sto(forces_path, times, ligNames, forces);
    end

    states_path = '';
    if report_states
        states_path = fullfile(output_dir, [output_prefix '_states.sto']);
        try
            sto = manager.getStateStorage();
        catch
            sto = manager.getStatesStorage();
        end
        sto.print(states_path);
    end

    results.forces_sto = forces_path;
    results.states_sto = states_path;
    results.model_path = modelPath;
    results.elapsed_s  = elapsed;
end


function [t, fRow] = eval_and_apply(model, state, actuators, specs)
    model.realizeVelocity(state);
    t = state.getTime();
    n = numel(specs);
    fRow = zeros(1, n);
    for i = 1:n
        gp = actuators{i}.getGeometryPath();
        L = gp.getLength(state);
        Ldot = gp.getLengtheningSpeed(state);
        L0 = specs(i).resting_length;
        if L0 > 0 && L > L0
            eps_val = log(L / L0);
            if specs(i).cpp_compat
                % Reproduce the 0.01 strain shift of NonLinearLigament.cpp
                eps_val = max(0, eps_val - 0.01);
            end
            edot = Ldot / L0;
            if eps_val > 0
                sigma = nlsr_devita_stress(specs(i).alpha, specs(i).beta, specs(i).eta, ...
                                           eps_val, edot, specs(i).k);
                fRow(i) = max(0, sigma * specs(i).area);
            else
                fRow(i) = 0;
            end
        else
            fRow(i) = 0;
        end
    end
    for i = 1:n
        actuators{i}.setOverrideActuation(state, fRow(i));
    end
    model.realizeDynamics(state);
end


function specs = convert_osim_xml(srcPath, dstPath)
    doc = xmlread(srcPath);
    nodes = doc.getElementsByTagName('NonLinearLigament');
    n = nodes.getLength();
    specs = struct('name', {}, 'resting_length', {}, 'pcsa_force', {}, ...
                   'eta', {}, 'alpha', {}, 'beta', {}, 'k', {}, ...
                   'area', {}, 'max_strain', {}, 'applies_force', {});

    % Collect nodes first since renaming changes live NodeList
    nodeList = cell(1, n);
    for i = 1:n
        nodeList{i} = nodes.item(i - 1);
    end

    for i = 1:n
        el = nodeList{i};
        s.name           = char(el.getAttribute('name'));
        s.resting_length = xml_num(el, 'resting_length', 0.04);
        s.pcsa_force     = xml_num(el, 'pcsa_force',     500.0);
        s.eta            = xml_num(el, 'eta_a',          50.0);
        s.alpha          = xml_num(el, 'alphaa_a',       2.0);
        s.beta           = xml_num(el, 'beta_a',         0.05);
        s.k              = xml_num(el, 'ka_a',           300.0);
        s.area           = xml_num(el, 'areaa_a',        1e-4);
        s.max_strain     = xml_num(el, 'max_strain',     0.15);
        s.applies_force  = xml_bool(el, 'appliesForce',  true);
        specs(end+1) = s; %#ok<AGROW>

        % Clone GeometryPath & appliesForce into a PathActuator
        pa = doc.createElement('PathActuator');
        pa.setAttribute('name', s.name);

        af = find_child(el, 'appliesForce');
        if ~isempty(af), pa.appendChild(af.cloneNode(true)); end
        gp = find_child(el, 'GeometryPath');
        if ~isempty(gp), pa.appendChild(gp.cloneNode(true)); end

        add_text_node(doc, pa, 'optimal_force', '1.0');
        add_text_node(doc, pa, 'min_control', '0.0');
        add_text_node(doc, pa, 'max_control', '1000000.0');

        el.getParentNode().replaceChild(pa, el);
    end

    xmlwrite(dstPath, doc);
end


function child = find_child(parent, tagName)
    child = [];
    children = parent.getChildNodes();
    for k = 0:children.getLength()-1
        c = children.item(k);
        if c.getNodeType() == 1 && strcmp(char(c.getNodeName()), tagName)
            child = c;
            return;
        end
    end
end


function val = xml_num(parent, tagName, defaultVal)
    val = defaultVal;
    c = find_child(parent, tagName);
    if ~isempty(c)
        num = str2double(strtrim(char(c.getTextContent())));
        if ~isnan(num), val = num; end
    end
end


function val = xml_bool(parent, tagName, defaultVal)
    val = defaultVal;
    c = find_child(parent, tagName);
    if ~isempty(c)
        txt = lower(strtrim(char(c.getTextContent())));
        val = any(strcmp(txt, {'true', '1', 'yes'}));
    end
end


function add_text_node(doc, parent, tagName, textVal)
    el = doc.createElement(tagName);
    el.appendChild(doc.createTextNode(textVal));
    parent.appendChild(el);
end


function write_forces_sto(path, times, ligNames, forces)
    fid = fopen(path, 'w');
    fprintf(fid, 'ForceReporter\n');
    fprintf(fid, 'version=1\n');
    fprintf(fid, 'nRows=%d\n', numel(times));
    fprintf(fid, 'nColumns=%d\n', 1 + numel(ligNames));
    fprintf(fid, 'inDegrees=no\n');
    fprintf(fid, 'endheader\n');
    fprintf(fid, '%s\n', strjoin([{'time'}, ligNames], '\t'));
    for r = 1:numel(times)
        fprintf(fid, '%.8f', times(r));
        for c = 1:numel(ligNames)
            fprintf(fid, '\t%.8f', forces(r, c));
        end
        fprintf(fid, '\n');
    end
    fclose(fid);
end


function delete_if_exists(p)
    if isfile(p), delete(p); end
end


function val = getopt(s, field, default)
    if isfield(s, field), val = s.(field); else, val = default; end
end
