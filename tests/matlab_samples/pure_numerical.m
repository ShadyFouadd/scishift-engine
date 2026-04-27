% pure_numerical.m
% Dense linear-algebra sandbox covering the most dangerous deviations:
%   - reshape column-major
%   - eig ordering
%   - matrix-multiply vs element-wise
%   - mldivide on a rectangular system

function [x, eigenvalues, B] = pure_numerical(data)
    % Reshape a flat vector into a 4x4 matrix. MATLAB fills column-first.
    A = reshape(data, 4, 4);

    % Eigendecomposition of a symmetric mix for demonstration.
    As = (A + A') / 2;
    [V, D] = eig(As);
    eigenvalues = diag(D);

    % Matrix multiplication (NOT element-wise).
    B = V * D * V';

    % Overdetermined system: column-stack A on top of A to force lstsq.
    C = [A; A];
    b = [ones(4, 1); 2*ones(4, 1)];
    x = C \ b;

    % A gratuitous elementwise operation to make sure .* survives.
    scaled = A .* 2.0;
    B = B + scaled;
end
