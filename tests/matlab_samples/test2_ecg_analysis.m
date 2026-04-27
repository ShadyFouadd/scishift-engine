% ecg_analysis.m
%
% ECG signal processing pipeline: bandpass filtering, R-peak detection,
% heart rate variability analysis, and spectral analysis.
%
% Stresses: butter, filtfilt, freqz, fft, spectrogram, findpeaks,
% xcorr, hilbert, interp1, sort, diff.

function ecg_analysis()
    % Simulate a realistic ECG signal
    fs = 500;                       % sampling rate (Hz)
    duration = 30;                  % seconds
    t = linspace(0, duration, fs*duration);
    N = length(t);

    % Generate synthetic ECG: QRS complexes + P/T waves + noise
    heart_rate_bpm = 72;
    rr_interval = 60 / heart_rate_bpm;
    ecg = zeros(1, N);

    % Place beats with slight heart rate variability
    rng(42);
    beat_times = 0;
    while beat_times(end) < duration - 1
        % Add natural HRV
        hrv = 0.05 * randn();
        next_beat = beat_times(end) + rr_interval + hrv;
        beat_times = [beat_times, next_beat];
    end

    % Construct ECG waveforms at each beat
    for bt = beat_times(beat_times < duration)
        ecg = ecg + generate_ecg_beat(t, bt);
    end

    % Add realistic noise sources
    baseline_wander = 0.15 * sin(2*pi*0.3*t);   % respiratory drift
    powerline = 0.05 * sin(2*pi*60*t);           % 60 Hz interference
    white_noise = 0.02 * randn(1, N);
    ecg_noisy = ecg + baseline_wander + powerline + white_noise;

    % === PREPROCESSING ===
    % Bandpass filter 0.5 - 40 Hz to remove baseline wander and high-freq noise
    low_cutoff = 0.5;
    high_cutoff = 40;
    order = 4;

    [b, a] = butter(order, [low_cutoff, high_cutoff] / (fs/2), 'bandpass');

    % Apply zero-phase filter
    ecg_filtered = filtfilt(b, a, ecg_noisy);

    % Notch filter for 60 Hz powerline
    [b_notch, a_notch] = butter(2, [58, 62] / (fs/2), 'stop');
    ecg_filtered = filtfilt(b_notch, a_notch, ecg_filtered);

    % Analyse filter characteristics
    [H, w] = freqz(b, a, 1024);
    freq_axis = w * fs / (2*pi);
    magnitude_db = 20 * log10(abs(H));

    % Find -3dB points
    idx_passband = find(magnitude_db > -3);
    if ~isempty(idx_passband)
        fprintf('Filter passband: %.2f - %.2f Hz\n', ...
            freq_axis(idx_passband(1)), freq_axis(idx_passband(end)));
    end

    % === R-PEAK DETECTION ===
    % Differentiate and square to emphasise QRS complexes
    ecg_diff = diff(ecg_filtered);
    ecg_squared = ecg_diff.^2;

    % Moving average integration
    window_size = round(0.15 * fs);      % 150 ms window
    ecg_integrated = conv(ecg_squared, ones(1, window_size)/window_size, 'same');

    % Detect peaks with minimum distance = 0.3s (max HR ~200 bpm)
    min_peak_distance = round(0.3 * fs);
    threshold = 0.3 * max(ecg_integrated);

    [peak_vals, peak_locs] = findpeaks(ecg_integrated, ...
        'MinPeakDistance', min_peak_distance, ...
        'MinPeakHeight', threshold);

    n_beats = length(peak_locs);
    fprintf('\nDetected %d beats over %.1f seconds\n', n_beats, duration);

    % === HEART RATE VARIABILITY ===
    % Compute RR intervals
    rr_intervals = diff(peak_locs) / fs;    % in seconds
    heart_rates = 60 ./ rr_intervals;        % in bpm

    % HRV metrics
    mean_hr = mean(heart_rates);
    sdnn = std(rr_intervals) * 1000;                    % ms
    rmssd = sqrt(mean(diff(rr_intervals).^2)) * 1000;   % ms

    fprintf('Mean heart rate: %.1f bpm\n', mean_hr);
    fprintf('SDNN: %.2f ms\n', sdnn);
    fprintf('RMSSD: %.2f ms\n', rmssd);

    % === SPECTRAL ANALYSIS ===
    % Interpolate RR intervals to uniform 4 Hz sampling for HRV spectrum
    rr_times = peak_locs(2:end) / fs;
    fs_hrv = 4;
    t_uniform = rr_times(1):(1/fs_hrv):rr_times(end);
    rr_uniform = interp1(rr_times, rr_intervals, t_uniform, 'spline');

    % Remove mean and apply Hann window
    rr_detrended = (rr_uniform - mean(rr_uniform)) .* hann(length(rr_uniform))';

    % Compute power spectrum
    [pxx, f] = periodogram(rr_detrended, [], [], fs_hrv);

    % Compute LF (0.04-0.15 Hz) and HF (0.15-0.4 Hz) power
    lf_band = (f >= 0.04) & (f <= 0.15);
    hf_band = (f >= 0.15) & (f <= 0.4);
    lf_power = trapz(f(lf_band), pxx(lf_band));
    hf_power = trapz(f(hf_band), pxx(hf_band));
    lf_hf_ratio = lf_power / hf_power;

    fprintf('\nFrequency-domain HRV:\n');
    fprintf('  LF power: %.4f ms^2\n', lf_power * 1e6);
    fprintf('  HF power: %.4f ms^2\n', hf_power * 1e6);
    fprintf('  LF/HF ratio: %.3f\n', lf_hf_ratio);

    % === SPECTROGRAM ===
    % Time-frequency analysis of the filtered ECG
    window_len = round(2 * fs);
    noverlap = round(0.75 * window_len);
    nfft = 2^nextpow2(window_len);

    [S, F, T] = spectrogram(ecg_filtered, hamming(window_len), ...
        noverlap, nfft, fs);

    % Find dominant frequency in each time window
    [~, max_freq_idx] = max(abs(S), [], 1);
    dominant_freqs = F(max_freq_idx);

    fprintf('\nMean dominant frequency: %.2f Hz\n', mean(dominant_freqs));

    % === AUTOCORRELATION ===
    % Cross-correlation of consecutive beats for morphology consistency
    if n_beats >= 2
        beat_window = round(0.4 * fs);
        beat1 = ecg_filtered(max(1, peak_locs(1)-beat_window):...
                              min(N, peak_locs(1)+beat_window));
        beat2 = ecg_filtered(max(1, peak_locs(2)-beat_window):...
                              min(N, peak_locs(2)+beat_window));

        % Align lengths
        min_len = min(length(beat1), length(beat2));
        [xc, lags] = xcorr(beat1(1:min_len), beat2(1:min_len), 'coeff');
        [max_corr, max_lag_idx] = max(xc);

        fprintf('\nBeat morphology correlation: %.4f\n', max_corr);
        fprintf('Lag at max correlation: %d samples\n', lags(max_lag_idx));
    end

    % Analytic signal via Hilbert transform for envelope detection
    analytic = hilbert(ecg_filtered);
    envelope = abs(analytic);
    instantaneous_phase = angle(analytic);
    instantaneous_freq = fs / (2*pi) * diff(unwrap(instantaneous_phase));

    fprintf('\nMean envelope amplitude: %.4f\n', mean(envelope));
    fprintf('Mean instantaneous frequency: %.2f Hz\n', mean(instantaneous_freq));
end


function beat = generate_ecg_beat(t, beat_time)
    % Generate a single ECG waveform centred at beat_time
    dt = t - beat_time;

    % P wave (atrial depolarisation)
    p = 0.15 * exp(-((dt + 0.18) / 0.03).^2);

    % Q wave
    q = -0.2 * exp(-((dt + 0.02) / 0.008).^2);

    % R wave (main spike)
    r = 1.2 * exp(-((dt - 0.0) / 0.015).^2);

    % S wave
    s = -0.3 * exp(-((dt - 0.02) / 0.012).^2);

    % T wave (ventricular repolarisation)
    t_wave = 0.35 * exp(-((dt - 0.25) / 0.05).^2);

    beat = p + q + r + s + t_wave;
end
