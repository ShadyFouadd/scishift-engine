% kinetics_fit.m
%
% Nonlinear curve fitting of multi-exponential decay data with
% bootstrap uncertainty estimation. Representative of time-resolved
% spectroscopy, fluorescence lifetime, or reaction kinetics analysis.
%
% Stresses: lsqcurvefit, optimset/optimoptions, bootstrp, corrcoef,
% normfit, prctile, polyfit, struct handling, cellfun.

function kinetics_fit()
    % Generate synthetic data with known parameters
    rng(1234);

    % True parameters: tri-exponential decay
    % y(t) = A1*exp(-k1*t) + A2*exp(-k2*t) + A3*exp(-k3*t) + c
    true_params = struct();
    true_params.A = [0.50, 0.30, 0.15];
    true_params.k = [10.0, 1.5, 0.2];    % rate constants (1/s)
    true_params.c = 0.05;                 % baseline

    % Generate time points (logarithmic spacing typical of kinetics)
    t_min = 0.001;
    t_max = 20;
    n_points = 150;
    tdata = logspace(log10(t_min), log10(t_max), n_points)';

    % Generate clean signal
    y_clean = tri_exp_model(true_params, tdata);

    % Add noise (heteroscedastic: larger absolute noise at larger signal)
    noise_std = 0.015 * (1 + 0.3 * y_clean);
    ydata = y_clean + noise_std .* randn(size(tdata));

    fprintf('=== SETUP ===\n');
    fprintf('Data points: %d\n', length(tdata));
    fprintf('Time range: %.3g to %.3g s\n', t_min, t_max);
    fprintf('True parameters:\n');
    fprintf('  A = [%.3f, %.3f, %.3f]\n', true_params.A);
    fprintf('  k = [%.3f, %.3f, %.3f]\n', true_params.k);
    fprintf('  c = %.3f\n', true_params.c);

    % === INITIAL FIT WITH lsqcurvefit ===
    % Initial guess (deliberately imperfect)
    x0 = [0.4, 0.25, 0.1, 8.0, 2.0, 0.3, 0.1];
    %     A1   A2    A3   k1   k2   k3   c

    % Bounds: amplitudes and rates must be positive
    lb = [0, 0, 0, 0, 0, 0, -inf];
    ub = [inf, inf, inf, inf, inf, inf, inf];

    % Options
    opts = optimoptions('lsqcurvefit', ...
        'Algorithm', 'trust-region-reflective', ...
        'Display', 'off', ...
        'MaxIterations', 500, ...
        'FunctionTolerance', 1e-10, ...
        'StepTolerance', 1e-10);

    % Fit
    [params_fit, resnorm, residual, exitflag, output] = ...
        lsqcurvefit(@flat_model, x0, tdata, ydata, lb, ub, opts);

    fprintf('\n=== INITIAL FIT ===\n');
    fprintf('Exit flag: %d\n', exitflag);
    fprintf('Iterations: %d\n', output.iterations);
    fprintf('Residual norm: %.6f\n', resnorm);

    % Unpack fitted parameters
    fitted = struct();
    fitted.A = params_fit(1:3);
    fitted.k = params_fit(4:6);
    fitted.c = params_fit(7);

    fprintf('Fitted parameters:\n');
    fprintf('  A = [%.4f, %.4f, %.4f]\n', fitted.A);
    fprintf('  k = [%.4f, %.4f, %.4f]\n', fitted.k);
    fprintf('  c = %.4f\n', fitted.c);

    % Goodness of fit
    y_fit = flat_model(params_fit, tdata);
    ss_res = sum((ydata - y_fit).^2);
    ss_tot = sum((ydata - mean(ydata)).^2);
    r_squared = 1 - ss_res / ss_tot;

    % Reduced chi-squared
    dof = length(tdata) - length(params_fit);
    chi2_red = ss_res / dof;

    fprintf('R^2 = %.6f\n', r_squared);
    fprintf('Reduced chi^2 = %.6f\n', chi2_red);

    % === RESIDUAL ANALYSIS ===
    % Test for normality of residuals
    [mu_res, sigma_res] = normfit(residual);
    fprintf('\n=== RESIDUAL ANALYSIS ===\n');
    fprintf('Residual mean: %.6f\n', mu_res);
    fprintf('Residual std:  %.6f\n', sigma_res);

    % Check for autocorrelation (Durbin-Watson)
    dw = sum(diff(residual).^2) / sum(residual.^2);
    fprintf('Durbin-Watson: %.4f (2.0 = no autocorrelation)\n', dw);

    % Residual-predictor correlation
    r_corr = corrcoef(tdata, residual);
    fprintf('Corr(t, residual): %.4f\n', r_corr(1, 2));

    % === BOOTSTRAP UNCERTAINTY ===
    n_boot = 500;
    fprintf('\n=== BOOTSTRAP (%d iterations) ===\n', n_boot);

    boot_params = zeros(n_boot, length(params_fit));
    n_data = length(tdata);

    for b = 1:n_boot
        % Resample with replacement
        idx = randi(n_data, n_data, 1);
        t_boot = tdata(idx);
        y_boot = ydata(idx);

        % Sort to maintain time ordering (helps fit stability)
        [t_boot, sort_idx] = sort(t_boot);
        y_boot = y_boot(sort_idx);

        try
            boot_fit = lsqcurvefit(@flat_model, params_fit, ...
                t_boot, y_boot, lb, ub, opts);
            boot_params(b, :) = boot_fit;
        catch
            boot_params(b, :) = NaN;
        end
    end

    % Remove failed fits
    valid = ~any(isnan(boot_params), 2);
    boot_params = boot_params(valid, :);
    fprintf('Successful bootstrap fits: %d / %d\n', sum(valid), n_boot);

    % Compute confidence intervals (percentile method)
    ci_low = prctile(boot_params, 2.5);
    ci_high = prctile(boot_params, 97.5);
    param_std = std(boot_params);

    param_names = {'A1', 'A2', 'A3', 'k1', 'k2', 'k3', 'c'};

    fprintf('\nBootstrap 95%% confidence intervals:\n');
    for i = 1:length(params_fit)
        fprintf('  %s = %.4f [%.4f, %.4f]  (std = %.4f)\n', ...
            param_names{i}, params_fit(i), ci_low(i), ci_high(i), ...
            param_std(i));
    end

    % === PARAMETER CORRELATIONS ===
    % Covariance matrix from bootstrap
    cov_matrix = cov(boot_params);
    corr_matrix = corrcoef(boot_params);

    % Find highly correlated parameter pairs
    fprintf('\nStrongly correlated parameters (|r| > 0.7):\n');
    n_params = length(params_fit);
    for i = 1:n_params
        for j = (i+1):n_params
            if abs(corr_matrix(i, j)) > 0.7
                fprintf('  %s vs %s: r = %.3f\n', ...
                    param_names{i}, param_names{j}, corr_matrix(i, j));
            end
        end
    end

    % === COMPARE WITH LINEAR INITIAL GUESS ===
    % Use log-linear fitting of tail to get better k3 estimate
    tail_mask = tdata > 5;
    if sum(tail_mask) > 10
        y_tail = ydata(tail_mask) - fitted.c;
        % Guard against log of negative numbers
        y_tail_pos = max(y_tail, 1e-6);
        p_tail = polyfit(tdata(tail_mask), log(y_tail_pos), 1);
        k3_linear = -p_tail(1);
        fprintf('\nLog-linear tail estimate of k3: %.4f\n', k3_linear);
        fprintf('Nonlinear fit k3:                %.4f\n', fitted.k(3));
    end

    % === MODEL COMPARISON ===
    % Try fitting with only 2 exponentials
    x0_bi = [0.5, 0.3, 5.0, 0.5, 0.1];
    lb_bi = [0, 0, 0, 0, -inf];
    ub_bi = [inf, inf, inf, inf, inf];

    [params_bi, resnorm_bi] = lsqcurvefit(@bi_exp_model, x0_bi, ...
        tdata, ydata, lb_bi, ub_bi, opts);

    % Akaike Information Criterion
    n = length(tdata);
    k_tri = length(params_fit);
    k_bi = length(params_bi);
    aic_tri = n * log(resnorm / n) + 2 * k_tri;
    aic_bi = n * log(resnorm_bi / n) + 2 * k_bi;

    fprintf('\n=== MODEL COMPARISON ===\n');
    fprintf('Tri-exponential:  RSS = %.6f, AIC = %.2f\n', resnorm, aic_tri);
    fprintf('Bi-exponential:   RSS = %.6f, AIC = %.2f\n', resnorm_bi, aic_bi);

    if aic_tri < aic_bi
        fprintf('Preferred model: tri-exponential (lower AIC)\n');
    else
        fprintf('Preferred model: bi-exponential (lower AIC)\n');
    end
end


function y = tri_exp_model(params, t)
    % Tri-exponential decay using struct parameters
    y = params.A(1) * exp(-params.k(1) * t) + ...
        params.A(2) * exp(-params.k(2) * t) + ...
        params.A(3) * exp(-params.k(3) * t) + ...
        params.c;
end


function y = flat_model(p, t)
    % Tri-exponential with flat parameter vector (for lsqcurvefit)
    A = p(1:3);
    k = p(4:6);
    c = p(7);
    y = A(1)*exp(-k(1)*t) + A(2)*exp(-k(2)*t) + A(3)*exp(-k(3)*t) + c;
end


function y = bi_exp_model(p, t)
    % Bi-exponential model
    y = p(1)*exp(-p(3)*t) + p(2)*exp(-p(4)*t) + p(5);
end
