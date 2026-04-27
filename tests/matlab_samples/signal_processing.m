% signal_processing.m
% Exercises the Signal Processing Toolbox mappings:
%   - butter + filtfilt + freqz (return-order swap)
%   - fft with unnecessary manual normalisation
%   - spectrogram
%   - findpeaks

function [y, peaks_idx, H] = signal_processing(x, Fs)
    % Design an 8th-order Butterworth lowpass at 100 Hz.
    [b, a] = butter(8, 100 / (Fs / 2), 'low');

    % Zero-phase filter.
    y = filtfilt(b, a, x);

    % Frequency response: MATLAB returns [H, W] (swapped vs scipy).
    [H, W] = freqz(b, a, 512, Fs);

    % Spectrum with redundant manual 1/N normalisation (converter should flag).
    N = length(x);
    X = fft(x) / N;

    % Short-time spectrum for plotting.
    [S, F, T] = spectrogram(y, hamming(256), 128, 512, Fs);

    % Peak detection.
    [pks, peaks_idx] = findpeaks(y, 'MinPeakHeight', 0.5);
end
