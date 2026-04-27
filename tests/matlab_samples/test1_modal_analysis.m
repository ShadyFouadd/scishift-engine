% modal_analysis.m
%
% Multi-degree-of-freedom undamped vibration analysis.
% Computes natural frequencies and mode shapes of a lumped-mass
% spring system, then simulates free vibration response.
%
% Stresses: eig, mldivide, reshape, matrix multiplication,
% conjugate transpose, sort, find, linspace, meshgrid, ode45.

function modal_analysis()
    % System parameters: 5-DOF spring-mass chain
    n = 5;
    m = [1.2, 1.0, 1.5, 1.0, 0.8];        % masses (kg)
    k = [500, 400, 600, 450, 350, 300];    % spring stiffnesses (N/m)

    % Build mass matrix (diagonal)
    M = diag(m);

    % Build stiffness matrix (tridiagonal)
    K = zeros(n, n);
    for i = 1:n
        K(i, i) = k(i) + k(i+1);
        if i > 1
            K(i, i-1) = -k(i);
            K(i-1, i) = -k(i);
        end
    end

    % Solve generalised eigenvalue problem: K*phi = omega^2 * M * phi
    [Phi, Omega2] = eig(K, M);

    % Extract eigenvalues and sort ascending
    omega2 = diag(Omega2);
    [omega2_sorted, idx] = sort(omega2);
    Phi_sorted = Phi(:, idx);

    % Natural frequencies in Hz
    freq_hz = sqrt(omega2_sorted) / (2*pi);

    fprintf('Natural frequencies (Hz):\n');
    for i = 1:n
        fprintf('  Mode %d: %.4f Hz\n', i, freq_hz(i));
    end

    % Mass-normalise the mode shapes: Phi' * M * Phi = I
    for i = 1:n
        norm_factor = sqrt(Phi_sorted(:, i)' * M * Phi_sorted(:, i));
        Phi_sorted(:, i) = Phi_sorted(:, i) / norm_factor;
    end

    % Verify orthogonality
    orthogonality_error = norm(Phi_sorted' * M * Phi_sorted - eye(n));
    fprintf('\nOrthogonality check: ||Phi''*M*Phi - I|| = %.2e\n', ...
        orthogonality_error);

    % Simulate free vibration response from initial conditions
    x0 = [0.1; 0; -0.05; 0; 0];     % initial displacements (m)
    v0 = zeros(n, 1);                % initial velocities

    % Modal coordinates at t=0
    q0 = Phi_sorted' * M * x0;
    qdot0 = Phi_sorted' * M * v0;

    % Time vector
    t = linspace(0, 2, 500);

    % Response in modal coordinates: q_i(t) = q0_i*cos(wi*t) + qdot0_i/wi*sin(wi*t)
    omega = sqrt(omega2_sorted);
    Q = zeros(n, length(t));
    for i = 1:n
        Q(i, :) = q0(i) * cos(omega(i) * t) + ...
                  (qdot0(i) / omega(i)) * sin(omega(i) * t);
    end

    % Transform back to physical coordinates
    X = Phi_sorted * Q;

    % Compute modal energies over time
    energies = compute_modal_energies(Q, Phi_sorted, M, K, omega);

    % Summary statistics
    max_displacements = max(abs(X), [], 2);
    fprintf('\nPeak displacements by DOF:\n');
    for i = 1:n
        fprintf('  DOF %d: %.4f m\n', i, max_displacements(i));
    end

    % Frequency response via ODE integration (sanity check)
    [t_ode, X_ode] = simulate_ode(M, K, x0, v0, 0.5);

    % Compare peak response from modal vs ODE
    peak_modal = max(abs(X(1, t <= 0.5)));
    peak_ode = max(abs(X_ode(:, 1)));
    fprintf('\nValidation (DOF 1 peak, first 0.5s):\n');
    fprintf('  Modal solution: %.6f m\n', peak_modal);
    fprintf('  ODE solution:   %.6f m\n', peak_ode);
    fprintf('  Relative diff:  %.2e\n', abs(peak_modal - peak_ode) / peak_modal);
end


function energies = compute_modal_energies(Q, Phi, M, K, omega)
    % Total energy in each mode over time
    [n, nt] = size(Q);
    energies = zeros(n, nt);

    for i = 1:n
        % Kinetic energy: 0.5 * qdot_i^2 (modal KE)
        % Potential energy: 0.5 * omega_i^2 * q_i^2
        qdot = gradient(Q(i, :), 1);
        ke = 0.5 * qdot.^2;
        pe = 0.5 * omega(i)^2 * Q(i, :).^2;
        energies(i, :) = ke + pe;
    end
end


function [t, X] = simulate_ode(M, K, x0, v0, t_end)
    % Assemble state-space form: y = [x; v]
    n = length(x0);
    A = [zeros(n), eye(n); -M\K, zeros(n)];

    % Initial condition
    y0 = [x0; v0];

    % Integrate using ode45
    opts = odeset('RelTol', 1e-8, 'AbsTol', 1e-10);
    [t, y] = ode45(@(t, y) A * y, [0, t_end], y0, opts);

    % Extract displacements
    X = y(:, 1:n);
end
