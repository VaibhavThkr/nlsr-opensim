function loaded = nlsr_load_plugin(dllPath)
% NLSR_LOAD_PLUGIN  Load the NLSR plugin DLL into OpenSim (auto-discovers if omitted).
%
%   loaded = nlsr_load_plugin()
%   loaded = nlsr_load_plugin(dllPath)
%
%   Parameters
%   ----------
%   dllPath : char (optional) — path to the compiled NLSR plugin DLL.
%             If omitted or empty, searches:
%               1. <nlsr_matlab>/bin/osimPlugin.dll (bundled/auto-built)
%               2. NLSR_PLUGIN_PATH environment variable
%               3. C:\OpenSim 4.*\plugins\osimPlugin.dll
%
%   Returns
%   -------
%   loaded : logical — true if native DLL was loaded, false if not found
%            (in which case nlsr_run_simulation automatically uses plugin-free mode).

    loaded = false;

    if nargin < 1 || isempty(dllPath)
        dllPath = find_bundled_dll();
    end

    if isempty(dllPath) || ~isfile(dllPath)
        warning('NLSR:DllNotFound', ...
            ['NLSR plugin DLL not found. Traditional DLL installation is NOT required:\n' ...
             '  - Call nlsr_run_simulation(modelPath) with no DLL for plugin-free mode, OR\n' ...
             '  - Run `nlsr-build-plugin` in Python if you have OpenSim 4.x SDK installed.']);
        return;
    end

    try
        import org.opensim.modeling.*;
    catch ME
        error('NLSR:OpenSimNotFound', ...
            ['OpenSim MATLAB API not found on MATLAB path.\n' ...
             'Add <OpenSim_Install>/sdk/matlab to your MATLAB path.\n' ...
             'Original error: %s'], ME.message);
    end

    try
        org.opensim.modeling.opensimCommon.LoadOpenSimLibrary(dllPath);
        fprintf('[NLSR] Plugin loaded: %s\n', dllPath);
        loaded = true;
    catch ME
        warning('NLSR:LoadFailed', ...
            'Failed to load NLSR plugin DLL (%s): %s\nFalling back to plugin-free mode.', ...
            dllPath, ME.message);
        loaded = false;
    end
end


function p = find_bundled_dll()
    p = '';
    here = fileparts(mfilename('fullpath'));
    candidates = {
        fullfile(here, 'bin', 'osimPlugin.dll'), ...
        fullfile(fileparts(here), 'nlsr_python', 'bin', 'osimPlugin.dll'), ...
        getenv('NLSR_PLUGIN_PATH')
    };

    d4 = dir('C:\OpenSim 4*');
    for k = 1:numel(d4)
        if d4(k).isdir
            candidates{end+1} = fullfile('C:\', d4(k).name, 'plugins', 'osimPlugin.dll'); %#ok<AGROW>
        end
    end

    for k = 1:numel(candidates)
        c = candidates{k};
        if ~isempty(c) && isfile(c)
            p = c;
            return;
        end
    end
end
