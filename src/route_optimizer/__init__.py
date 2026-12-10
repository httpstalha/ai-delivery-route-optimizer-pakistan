"""AI delivery route optimizer for Pakistani courier operations.

Given a depot and a list of delivery stops, produces an optimized
visiting order (nearest-neighbour + 2-opt) and quantifies the distance,
time and fuel saved versus visiting stops in input order.
"""

from .optimizer import compare_methods, optimize_route

__version__ = "0.1.0"

__all__ = ["optimize_route", "compare_methods", "__version__"]
