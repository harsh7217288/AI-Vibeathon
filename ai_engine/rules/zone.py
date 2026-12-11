
import cv2
import numpy as np


def is_inside_zone(
    point: tuple[float, float],
    polygon: list[tuple[int, int]]
) -> bool:

    # Convert polygon into OpenCV's required format
    polygon_array = np.array(
        polygon,
        dtype=np.int32
    )

    # Check whether the point is inside the polygon
    result = cv2.pointPolygonTest(
        polygon_array,
        point,
        False
    )

    # Include boundary points as inside
    return result >= 0
