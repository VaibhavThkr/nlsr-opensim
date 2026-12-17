function T = nlsr_read_sto(stoPath)
% NLSR_READ_STO  Read an OpenSim Storage (.sto) file into a MATLAB table.
%
%   T = nlsr_read_sto(stoPath)
%
%   Parameters
%   ----------
%   stoPath : char — path to the .sto file
%
%   Returns
%   -------
%   T : MATLAB table where the first column is 'time' and each remaining
%       column is a signal (force, state, etc.) from the storage file.
%
%   Example
%   -------
%       T = nlsr_read_sto('results/simulation_forces.sto');
%       plot(T.time, T.aaUCL);
%       xlabel('Time (s)'); ylabel('Tension (N)');
%
%   See also: nlsr_get_tension, nlsr_run_simulation

    if ~isfile(stoPath)
        error('NLSR:FileNotFound', 'STO file not found: %s', stoPath);
    end

    % ── 1. Read all lines ─────────────────────────────────────────────────────
    fid = fopen(stoPath, 'r');
    lines = {};
    while ~feof(fid)
        lines{end+1} = fgetl(fid); %#ok<AGROW>
    end
    fclose(fid);

    % ── 2. Find 'endheader' ───────────────────────────────────────────────────
    data_start = -1;
    for i = 1:numel(lines)
        if strcmpi(strtrim(lines{i}), 'endheader')
            data_start = i + 1;
            break;
        end
    end
    if data_start < 0
        error('NLSR:ParseError', 'No endheader found in %s', stoPath);
    end

    % ── 3. Parse column names ─────────────────────────────────────────────────
    col_line = strtrim(lines{data_start});
    col_names = strsplit(col_line);
    data_start = data_start + 1;

    % ── 4. Parse numeric data ─────────────────────────────────────────────────
    num_lines = {};
    for i = data_start:numel(lines)
        ln = strtrim(lines{i});
        if isempty(ln) || ln(1) == '#'
            continue;
        end
        num_lines{end+1} = ln; %#ok<AGROW>
    end

    if isempty(num_lines)
        error('NLSR:ParseError', 'No data rows found in %s', stoPath);
    end

    data = zeros(numel(num_lines), numel(col_names));
    for i = 1:numel(num_lines)
        vals = sscanf(num_lines{i}, '%f');
        n = min(numel(vals), numel(col_names));
        data(i, 1:n) = vals(1:n)';
    end

    % ── 5. Build table ────────────────────────────────────────────────────────
    % Sanitise column names for MATLAB (replace . and - with _)
    safe_names = regexprep(col_names, '[.\-\s]', '_');
    % Ensure valid MATLAB identifiers
    for j = 1:numel(safe_names)
        if ~isvarname(safe_names{j})
            safe_names{j} = matlab.lang.makeValidName(safe_names{j});
        end
    end

    T = array2table(data(:, 1:numel(safe_names)), 'VariableNames', safe_names);
end
