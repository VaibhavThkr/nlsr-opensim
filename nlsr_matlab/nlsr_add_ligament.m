function nlsr_add_ligament(model, ligamentName, bodyA, locA, bodyB, locB, params, outputPath)
% NLSR_ADD_LIGAMENT  Create and add a new NonLinearLigament to a model.
%
%   nlsr_add_ligament(model, ligamentName, bodyA, locA, bodyB, locB, params)
%   nlsr_add_ligament(..., outputPath)
%
%   Parameters
%   ----------
%   model        : org.opensim.modeling.Model — loaded OpenSim model
%   ligamentName : char — unique name for the new ligament
%   bodyA        : char — name of the origin body (e.g. 'humerus')
%   locA         : [x y z] — origin point in bodyA frame (metres)
%   bodyB        : char — name of the insertion body (e.g. 'ulna')
%   locB         : [x y z] — insertion point in bodyB frame (metres)
%   params       : struct — NLSR parameters (see nlsr_set_params for fields)
%   outputPath   : char (optional) — if provided, save model to this .osim path
%
%   Example
%   -------
%       p.resting_length=0.04; p.pcsa_force=400; p.eta=50;
%       p.alpha=2; p.beta=0.05; p.k=300; p.area=1.5e-4; p.max_strain=0.15;
%       nlsr_add_ligament(model, 'newUCL', 'humerus', [0.01 -0.02 0.0], ...
%                                          'ulna',    [0.00 -0.03 0.01], ...
%                                          p, 'elbow_with_newUCL.osim');
%
%   See also: nlsr_set_params, nlsr_get_params

    import org.opensim.modeling.*;

    % Create NonLinearLigament object
    nll = NonLinearLigament();
    nll.setName(ligamentName);

    % Set parameters
    nlsr_set_params_on_obj(nll, params);

    % Add path points
    bA = model.getBodySet().get(bodyA);
    bB = model.getBodySet().get(bodyB);

    gp = nll.updGeometryPath();
    ptA = PathPoint();
    ptA.setLocation(Vec3(locA(1), locA(2), locA(3)));
    ptA.setBody(bA);
    gp.getPathPointSet().adoptAndAppend(ptA);

    ptB = PathPoint();
    ptB.setLocation(Vec3(locB(1), locB(2), locB(3)));
    ptB.setBody(bB);
    gp.getPathPointSet().adoptAndAppend(ptB);

    % Add to model
    model.addForce(nll);
    model.finalizeConnections();
    fprintf('[NLSR] Added ligament ''%s'' (%s → %s)\n', ligamentName, bodyA, bodyB);

    % Optionally save
    if nargin >= 8 && ~isempty(outputPath)
        model.printToXML(outputPath);
        fprintf('[NLSR] Model saved: %s\n', outputPath);
    end
end


% ── Internal helper (sets params on a live NLL Java object) ──────────────────
function nlsr_set_params_on_obj(nll, params)
    if isfield(params, 'resting_length'),  nll.setRestingLength(params.resting_length);   end
    if isfield(params, 'pcsa_force'),      nll.setMaxIsometricForce(params.pcsa_force);   end
    if isfield(params, 'eta'),             nll.setEtaA(params.eta);                       end
    if isfield(params, 'alpha'),           nll.setAlphaA(params.alpha);                   end
    if isfield(params, 'beta'),            nll.setBetaA(params.beta);                     end
    if isfield(params, 'k'),               nll.setKaA(params.k);                          end
    if isfield(params, 'area'),            nll.setAreaA(params.area);                     end
    if isfield(params, 'max_strain'),      nll.setMaxStrain(params.max_strain);           end
end
