"""Geographic distance helpers (pure Python, no dependencies).

Distances are straight-line ("as the crow flies") great-circle distances
via the haversine formula. That is an approximation of road distance —
see the README limitations — but it is consistent for comparing route
orderings, which is what an optimizer needs.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

EARTH_RADIUS_KM = 6371.0

# A point is a (latitude, longitude) pair in decimal degrees.
Point = tuple[float, float]


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres between two coordinates.

    >>> round(haversine_km(29.3956, 71.6836, 31.5204, 74.3587))  # Bahawalpur -> Lahore
    349
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    # Clamp against tiny floating-point overshoot near the antipode.
    a = min(1.0, max(0.0, a))
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def distance_matrix(points: Sequence[Point]) -> list[list[float]]:
    """Symmetric pairwise distance matrix (km) for ``points``.

    ``matrix[i][j]`` is the haversine distance between points ``i`` and
    ``j``; the diagonal is zero. Only the upper triangle is computed and
    mirrored, so the matrix is exactly symmetric.
    """
    n = len(points)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        lat_i, lng_i = points[i]
        for j in range(i + 1, n):
            lat_j, lng_j = points[j]
            d = haversine_km(lat_i, lng_i, lat_j, lng_j)
            matrix[i][j] = d
            matrix[j][i] = d
    return matrix
