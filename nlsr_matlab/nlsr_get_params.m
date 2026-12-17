function params = nlsr_get_params(model, ligamentName)
% NLSR_GET_PARAMS  Read all NonLinearLigament parameters from a model.
%
%   params = nlsr_get_params(model, ligamentName)
%
%   Parameters
%   ----------
%   model        : org.opensim.modeling.Model — loaded OpenSim model object
%   ligamentName : char — name of the NonLinearLigament in the model
%
%   Returns
%   -------
%   params : struct with fields:
%              .resting_length  (m)
%              .pcsa_force      (N)
%              .eta
%              .alpha
%              .beta
%              .k
%              .area            (m^2)
%              .max_strain
%
%   Example
%   -------
%       model = org.opensim.modeling.Model('elbow.osim');
%       p = nlsr_get_params(model, 'aaUCL');
%       fprintf('Resting length: %.4f m\n', p.resting_length);
%
%   See also: nlsr_set_params

    import org.opensim.modeling.*;

    forceSet = model.getForceSet();
    idx = forceSet.getIndex(ligamentName);
    if idx < 0
        error('NLSR:NotFound', ...
            'No force named ''%s'' found in model.', ligamentName);
    end

    force = forceSet.get(idx);
    nll = NonLinearLigament.safeDownCast(force);
    if isempty(nll)
        error('NLSR:WrongType', ...
            '''%s'' is not a NonLinearLigament.', ligamentName);
    end

    params.resting_length = nll.getRestingLength();
    params.pcsa_force     = nll.getMaxIsometricForce();
    params.eta            = nll.getEtaA();
    params.alpha          = nll.getAlphaA();
    params.beta           = nll.getBetaA();
    params.k              = nll.getKaA();
    params.area           = nll.getAreaA();
    params.max_strain     = nll.getMaxStrain();
end
