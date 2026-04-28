from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class AxisTransform:
    matrix: NDArray[np.float64]
    scale: float = 1.0

    def apply_points(self, points: NDArray[np.float64]) -> NDArray[np.float64]:
        return (points @ self.matrix.T) * self.scale

    def apply_normals(self, normals: NDArray[np.float64]) -> NDArray[np.float64]:
        transformed = normals @ self.matrix.T
        lengths = np.linalg.norm(transformed, axis=1)
        return transformed / lengths[:, None]


def default_trenchbroom_to_halo(scale: float = 1.0 / 32.0) -> AxisTransform:
    return AxisTransform(
        matrix=np.array(
            [
                [1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0],
                [0.0, 1.0, 0.0],
            ],
            dtype=np.float64,
        ),
        scale=scale,
    )