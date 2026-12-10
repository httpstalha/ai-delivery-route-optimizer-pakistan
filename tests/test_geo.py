"""Haversine distance and distance-matrix tests."""

from __future__ import annotations

import math

import pytest

from route_optimizer.geo import distance_matrix, haversine_km

BAHAWALPUR = (29.3956, 71.6836)
LAHORE = (31.5204, 74.3587)
KARACHI = (24.8608, 67.0011)


def test_zero_distance_to_self():
    assert haversine_km(*BAHAWALPUR, *BAHAWALPUR) == 0.0


def test_one_degree_of_latitude():
    # 1 degree of latitude is ~111.19 km anywhere on Earth.
    assert haversine_km(0.0, 0.0, 1.0, 0.0) == pytest.approx(111.195, abs=0.01)
    assert haversine_km(29.0, 71.0, 30.0, 71.0) == pytest.approx(111.195, abs=0.01)


def test_bahawalpur_to_lahore_known_distance():
    assert haversine_km(*BAHAWALPUR, *LAHORE) == pytest.approx(348.6, abs=1.0)


def test_lahore_to_karachi_known_distance():
    assert haversine_km(*LAHORE, *KARACHI) == pytest.approx(1033.0, abs=5.0)


def test_distance_is_symmetric():
    assert haversine_km(*BAHAWALPUR, *KARACHI) == haversine_km(
        *KARACHI, *BAHAWALPUR
    )


def test_antipodal_distance_is_half_circumference():
    assert haversine_km(0.0, 0.0, 0.0, 180.0) == pytest.approx(
        math.pi * 6371.0, abs=0.1
    )


def test_longitude_degree_shrinks_with_latitude():
    equator = haversine_km(0.0, 0.0, 0.0, 1.0)
    north = haversine_km(60.0, 0.0, 60.0, 1.0)
    assert north < equator * 0.6


def test_distance_matrix_shape_diagonal_and_symmetry():
    points = [BAHAWALPUR, LAHORE, KARACHI]
    matrix = distance_matrix(points)
    assert len(matrix) == 3
    assert all(len(row) == 3 for row in matrix)
    assert all(matrix[i][i] == 0.0 for i in range(3))
    for i in range(3):
        for j in range(3):
            assert matrix[i][j] == matrix[j][i]
    assert matrix[0][1] == pytest.approx(348.6, abs=1.0)


def test_distance_matrix_duplicate_points():
    matrix = distance_matrix([BAHAWALPUR, BAHAWALPUR, LAHORE])
    assert matrix[0][1] == 0.0
    assert matrix[0][2] == matrix[1][2]


def test_distance_matrix_empty_and_single():
    assert distance_matrix([]) == []
    assert distance_matrix([BAHAWALPUR]) == [[0.0]]
