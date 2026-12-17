function nlsr_set_params(model, ligamentName, params)
% NLSR_SET_PARAMS  Set NonLinearLigament parameters on an existing model.
%
%   nlsr_set_params(model, ligamentName, params)
%
%   Parameters
%   ----------
%   model        : org.opensim.modeling.Model — loaded OpenSim model object
%   ligamentName : char — name of the NonLinearLigament force in the model
%   params       : struct with any of the following fields:
%                    .resting_length  (m)
%                    .pcsa_force      (N)
%                    .eta             (viscosity)
%                    .alpha           (Weibull shape)
%                    .beta            (Weibull scale)
%                    .k               (stiffness constant)
%                    .area            (m^2)
%                    .max_strain      (dimensionless)
%
%   Only fields present in params are updated; missing fields are left unchanged.
%
%   Example
%   -------
%       import org.opensim.modeling.*;
%       model = Model('elbow.osim');
%       p.resting_length = 0.040;
%       p.pcsa_force     = 400.0;
%       p.eta            = 75.0;
%       nlsr_set_params(model, 'aaUCL', p);
%       model.printToXML('elbow_updated.osim');
%
%   See also: nlsr_get_params, nlsr_load_plugin

    import org.opensim.modeling.*;

    % Locate the force
    forceSet = model.getForceSet();
    idx = forceSet.getIndex(ligamentName);
    if idx < 0
        error('NLSR:NotFound', ...
            'No force named ''%s'' found in model.', ligamentName);
    end

    force = forceSet.get(idx);

    % Downcast to NonLinearLigament
    nll = NonLinearLigament.safeDownCast(force);
    if isempty(nll)
        error('NLSR:WrongType', ...
            '''%s'' exists but is not a NonLinearLigament (got %s).', ...
            ligamentName, char(force.getConcreteClassName()));
    end

    % Apply each param if present in struct
    if isfield(params, 'resting_length')
        nll.setRestingLength(params.resting_length);
    end
    if isfield(params, 'pcsa_force')
        nll.setMaxIsometricForce(params.pcsa_force);
    end
    if isfield(params, 'eta')
        nll.setEtaA(params.eta);
    end
    if isfield(params, 'alpha')
        nll.setAlphaA(params.alpha);
    end
    if isfield(params, 'beta')
        nll.setBetaA(params.beta);
    end
    if isfield(params, 'k')
        nll.setKaA(params.k);
    end
    if isfield(params, 'area')
        nll.setAreaA(params.area);
    end
    if isfield(params, 'max_strain')
        nll.setMaxStrain(params.max_strain);
    end

    fprintf('[NLSR] %s params updated.\n', ligamentName);
end
