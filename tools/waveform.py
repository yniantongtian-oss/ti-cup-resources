"""Compare voltage samples with a reference trace, without extrapolating."""

import argparse
import csv
import json
import math
from bisect import bisect_left
from pathlib import Path


def read_trace(path):
    """Load finite, strictly increasing time/voltage pairs in seconds and volts."""
    points = []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle, strict=True)
        if next(reader, None) != ["time_s", "voltage_V"]:
            raise ValueError(f"{path}: expected header time_s,voltage_V")
        for fields in reader:
            try:
                t, v = map(float, fields)
            except ValueError as exc:
                raise ValueError(f"{path}:{reader.line_num}: expected two numbers") from exc
            if not math.isfinite(t) or not math.isfinite(v):
                raise ValueError(f"{path}:{reader.line_num}: non-finite sample")
            if points and t <= points[-1][0]:
                raise ValueError(f"{path}:{reader.line_num}: time_s must increase strictly")
            points.append((t, v))
    if not points:
        raise ValueError(f"{path}: no samples")
    return points


def compare(reference, samples, max_error_v=None):
    """Linearly interpolate the reference at each sample and summarize residuals."""
    if max_error_v is not None and (not math.isfinite(max_error_v) or max_error_v < 0):
        raise ValueError("max-error-v must be finite and nonnegative")
    model = read_trace(reference)
    if len(model) < 2:
        raise ValueError("need at least two reference points")
    times = [point[0] for point in model]
    observed = read_trace(samples)
    worst = -1.0
    norm = 0.0
    for time, voltage in observed:
        if not times[0] <= time <= times[-1]:
            raise ValueError(f"sample at {time} s outside reference range [{times[0]}, {times[-1]}] s")
        right = bisect_left(times, time)
        expected = model[right][1]
        if times[right] != time:
            t0, v0 = model[right - 1]
            span = times[right] - t0
            if not math.isfinite(span):
                raise ValueError("reference time span too large")
            weight = (time - t0) / span
            expected = (1 - weight) * v0 + weight * expected
        error = abs(voltage - expected)
        norm = math.hypot(norm, error)
        if not math.isfinite(norm):
            raise ValueError("voltage error too large")
        if error > worst:
            worst, worst_time = error, time
    return {
        "samples": len(observed),
        "rmse_V": norm / math.sqrt(len(observed)),
        "max_abs_error_V": worst,
        "worst_time_s": worst_time,
        "limit_V": max_error_v,
        "within_limit": None if max_error_v is None else worst <= max_error_v,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path, help="model CSV (time_s,voltage_V)")
    parser.add_argument("samples", type=Path, help="sample CSV (time_s,voltage_V)")
    parser.add_argument("--max-error-v", type=float, help="optional inclusive absolute error limit in volts")
    args = parser.parse_args(argv)
    try:
        result = compare(args.reference, args.samples, args.max_error_v)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, allow_nan=False, indent=2))
    return 1 if result["within_limit"] is False else 0


if __name__ == "__main__":
    raise SystemExit(main())
