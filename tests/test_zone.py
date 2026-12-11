
from ai_engine.rules.zone import is_inside_zone


restricted_zone = [
    (100, 100),
    (200, 100),
    (200, 200),
    (100, 200)
]


test_points = [
    (150, 150),  # Inside
    (50, 50),    # Outside
    (100, 150),  # Boundary
    (250, 250)   # Outside
]


for point in test_points:

    result = is_inside_zone(
        point,
        restricted_zone
    )

    print(
        f"Point: {point} | Inside: {result}"
    )
