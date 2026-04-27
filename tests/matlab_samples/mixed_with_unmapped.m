% mixed_with_unmapped.m
% Mixes mapped core-MATLAB and Signal Processing calls with EasySpin
% functions (pepper, esfit) and a lab-local helper (myCustomFunc).
% The converter must:
%   - convert the mapped calls,
%   - preserve the unmapped calls as commented pseudocode,
%   - flag each unmapped function in the changelog.

function result = mixed_with_unmapped(fieldAxis)
    % Spin system struct -- plain MATLAB struct.
    Sys = struct('g', [2.0023, 2.0056, 2.0089], 'lwpp', 0.3);
    Exp = struct('mwFreq', 9.4, 'Range', [320 360], 'nPoints', 1024);

    % Unmapped: EasySpin pepper() -- powder EPR simulation.
    [B, spc] = pepper(Sys, Exp);

    % Normalise the simulation (mapped core-MATLAB only).
    spc = spc / max(spc);

    % Smooth with a Butterworth filter (signal toolbox -- mapped).
    [b, a] = butter(4, 0.1, 'low');
    spc_smooth = filtfilt(b, a, spc);

    % Find spectral peaks (signal toolbox -- mapped).
    [pks, locs] = findpeaks(spc_smooth, 'MinPeakProminence', 0.05);

    % Unmapped: EasySpin esfit() -- non-linear EPR parameter fit.
    % (Calls back the simulation inside; converter has no hope of auto-mapping.)
    fitResult = esfit(spc, @pepper, Sys, {'g(1)', 'lwpp'}, Exp);

    % Unmapped: local lab helper (this will not exist in a site-packages search).
    summary = myCustomFunc(fitResult, fieldAxis);

    % Mapped: reshape + matrix multiply used in the downstream report.
    M = reshape(fieldAxis, [], 2);
    result = M' * M;
end
