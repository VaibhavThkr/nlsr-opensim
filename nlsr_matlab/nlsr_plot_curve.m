function fig = nlsr_plot_curve(params, strainRates, options)
% NLSR_PLOT_CURVE  Plot NLSR Devita force-length curves at multiple strain rates.
%
%   fig = nlsr_plot_curve(params)
%   fig = nlsr_plot_curve(params, strainRates)
%   fig = nlsr_plot_curve(params, strainRates, options)
%
%   Parameters
%   ----------
%   params      : struct — NLSR ligament parameters (see nlsr_force_length_curve)
%   strainRates : vector of strain rates to plot (default [0, 0.1, 0.5, 1.0])
%   options     : struct (optional) with fields:
%                   .title     char  (default 'NLSR Devita Force-Length Curves')
%                   .n_points  int   (default 99)
%                   .fig_size  [w h] in pixels (default [800 500])
%
%   Returns
%   -------
%   fig : MATLAB Figure handle
%
%   Example
%   -------
%       p.alpha=2; p.beta=0.05; p.eta=50; p.k=300;
%       p.max_strain=0.15; p.resting_length=0.04;
%       p.pcsa_force=400; p.area=1.5e-4;
%       nlsr_plot_curve(p, [0, 0.1, 0.5, 1.0]);
%
%   See also: nlsr_force_length_curve, nlsr_devita_stress

    if nargin < 2 || isempty(strainRates)
        strainRates = [0, 0.1, 0.5, 1.0];
    end
    if nargin < 3,  options = struct();  end

    plot_title = getopt(options, 'title',    'NLSR Devita Force-Length Curves');
    n_points   = getopt(options, 'n_points', 99);
    fig_size   = getopt(options, 'fig_size', [800 500]);

    % Colour map: viridis-inspired
    n_rates = numel(strainRates);
    colors  = parula(n_rates + 2);
    colors  = colors(2:end-1, :);

    fig = figure('Position', [100 100 fig_size(1) fig_size(2)], ...
                 'Color', [0.98 0.98 0.98]);
    ax = axes(fig);
    hold(ax, 'on');

    for i = 1:n_rates
        [lam, fm] = nlsr_force_length_curve(params, strainRates(i), n_points);
        plot(ax, lam, fm, 'LineWidth', 2, 'Color', colors(min(i, size(colors,1)), :), ...
             'DisplayName', sprintf('\\dot{\\epsilon} = %.2f s^{-1}', strainRates(i)));
    end

    hold(ax, 'off');
    xlabel(ax, 'Stretch ratio \lambda = L / L_0', 'FontSize', 12);
    ylabel(ax, 'Normalised force F / F_{max}', 'FontSize', 12);
    title(ax, plot_title, 'FontSize', 13, 'FontWeight', 'bold');
    legend(ax, 'Title', 'Strain rate', 'Location', 'northwest', 'FontSize', 10);
    grid(ax, 'on');
    ax.GridLineStyle = '--';
    ax.GridAlpha = 0.4;
    box(ax, 'on');
    set(ax, 'FontSize', 11);
end


function val = getopt(s, field, default)
    if isfield(s, field),  val = s.(field);
    else,                  val = default;
    end
end
