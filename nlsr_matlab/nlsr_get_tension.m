function [time, tension] = nlsr_get_tension(stoPath, ligamentName)
% NLSR_GET_TENSION  Extract tension time series for a ligament from a .sto file.
%
%   [time, tension] = nlsr_get_tension(stoPath, ligamentName)
%
%   Parameters
%   ----------
%   stoPath      : char — path to the ForceReporter .sto file
%   ligamentName : char — name of the ligament (must match model force name)
%
%   Returns
%   -------
%   time    : column vector of time values (s)
%   tension : column vector of ligament tension values (N)
%
%   Example
%   -------
%       [t, F] = nlsr_get_tension('results/simulation_forces.sto', 'aaUCL');
%       plot(t, F);
%       xlabel('Time (s)'); ylabel('aaUCL Tension (N)');
%
%   See also: nlsr_read_sto, nlsr_run_simulation

    T = nlsr_read_sto(stoPath);

    % Time column
    if ismember('time', T.Properties.VariableNames)
        time = T.time;
    else
        time = (0:height(T)-1)';
        warning('NLSR:NoTimeColumn', 'No ''time'' column found; using row indices.');
    end

    % Find tension column — exact match first, then partial
    cols = T.Properties.VariableNames;
    safe_name = matlab.lang.makeValidName(ligamentName);

    if ismember(safe_name, cols)
        tension = T.(safe_name);
        return;
    end

    % Partial match
    matches = cols(contains(cols, safe_name, 'IgnoreCase', true));
    if isempty(matches)
        % Try the original name with dots/dashes replaced
        matches = cols(contains(cols, regexprep(ligamentName, '[.\-]', '_'), 'IgnoreCase', true));
    end

    if numel(matches) == 1
        tension = T.(matches{1});
    elseif numel(matches) > 1
        warning('NLSR:AmbiguousColumn', ...
            'Multiple columns match ''%s'': %s. Using first.', ...
            ligamentName, strjoin(matches, ', '));
        tension = T.(matches{1});
    else
        error('NLSR:ColumnNotFound', ...
            'No column matching ''%s'' in %s.\nAvailable: %s', ...
            ligamentName, stoPath, strjoin(cols, ', '));
    end
end
