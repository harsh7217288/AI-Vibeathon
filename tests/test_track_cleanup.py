
from ai_engine.rules.intrusion_detector import IntrusionDetector

zone = [
    (100, 100),
    (200, 100),
    (200, 200),
    (100, 200)
]

detector = IntrusionDetector(
    restricted_zone=zone,
    track_timeout_seconds=5
)

person_inside = {
    "track_id": 3,
    "class_name": "person",
    "bbox": [110, 120, 150, 160]
}

# First observation
detector.process([person_inside], 0)

print("At 0 seconds:", detector.track_states)

# Missing for 3 seconds
detector.process([], 3)

print("At 3 seconds:", detector.track_states)

assert 3 in detector.track_states

# Missing for exactly 5 seconds
detector.process([], 5)

print("At 5 seconds:", detector.track_states)

assert 3 in detector.track_states

# Missing for 5.1 seconds
detector.process([], 5.1)

print("At 5.1 seconds:", detector.track_states)

assert 3 not in detector.track_states
assert 3 not in detector.last_seen

print("\nTrack cleanup test passed!")
