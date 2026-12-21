"""Optional corner data carried by the two UV sets after the atlas."""

from math import isfinite

import numpy as np

from .profiles import number


UV_NAMES = ("UVMap", "LocalUV", "Controls")
_MAX_FLOAT = float(np.finfo(np.float32).max)


def corners(values, count):
    """Validate a complete row before changing topology or allocating layers."""
    if values is None:
        return ()
    try:
        row = iter(values)
    except TypeError:
        raise ValueError("channels: expected one pair of pairs per corner") from None
    result = []
    for i, value in enumerate(row):
        try:
            (u, v), (x, y) = value
        except (TypeError, ValueError):
            raise ValueError(f"channels: expected ((u, v), (x, y)) at corner {i}") from None
        try:
            uv = number(u, "LocalUV"), number(v, "LocalUV")
            controls = number(x, "Controls"), number(y, "Controls")
        except OverflowError:
            raise ValueError(f"channels: outside numeric range at corner {i}") from None
        if any(abs(c) > _MAX_FLOAT for c in uv):
            raise ValueError(f"LocalUV: outside float32 range at corner {i}")
        if any(not 0 <= c <= 1 for c in controls):
            raise ValueError(f"Controls: expected values in [0, 1] at corner {i}")
        result.append((uv, controls))
    if len(result) != count:
        raise ValueError(f"channels: expected {count} corners, got {len(result)}")
    return result


def grid(channels, width, height, closed=False):
    """Sample both sides of each wrap, sharing geometry but not UV corners."""
    intervals = height if closed else height - 1
    if channels is None:
        return [()] * (intervals + 1)
    if not callable(channels):
        raise ValueError("channels: expected a function of (u, v)")
    return [corners((channels(i / width, j / intervals) for i in range(width + 1)), width + 1)
            for j in range(intervals + 1)]


def inspect_channels(builder, errors):
    """Check the declared slots by name even if a construction layer was removed."""
    layers = builder.bm.loops.layers.uv
    names = layers.keys()
    enabled = builder._channel_layers is not None
    report = dict(enabled=enabled, order=names)
    if not enabled:
        return report
    if tuple(names[:len(UV_NAMES)]) != UV_NAMES:
        errors.append(f"Expected UV layers {list(UV_NAMES)} in order, got {names}")
    for name in UV_NAMES[1:]:
        layer = layers.get(name)
        if layer is None:
            continue
        low, high = [float("inf")] * 2, [float("-inf")] * 2
        invalid = total = 0
        for face in builder.bm.faces:
            for loop in face.loops:
                pair = loop[layer].uv
                total += 1
                if not all(isfinite(c) and (name != "Controls" or 0 <= c <= 1) for c in pair):
                    invalid += 1
                    continue
                for i, c in enumerate(pair):
                    low[i] = min(low[i], c)
                    high[i] = max(high[i], c)
        if invalid:
            errors.append(f"{invalid} invalid {name} corners")
        report[name] = dict(corners=total, invalid=invalid, min=low if total > invalid else None,
                            max=high if total > invalid else None)
    return report
