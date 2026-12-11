
# from ai_engine.rules.intrusion_detector import IntrusionDetector


# restricted_zone = [
#     (100, 100),
#     (200, 100),
#     (200, 200),
#     (100, 200)
# ]

# detector = IntrusionDetector(restricted_zone)


# # Simulated positions of Person ID 3
# test_frames = [

#     {
#         "track_id": 3,
#         "class_name": "person",
#         "bbox": [110, 40, 150, 90]
#     },

#     {
#         "track_id": 3,
#         "class_name": "person",
#         "bbox": [110, 80, 150, 140]
#     },

#     {
#         "track_id": 3,
#         "class_name": "person",
#         "bbox": [110, 100, 150, 160]
#     },

#     {
#         "track_id": 3,
#         "class_name": "person",
#         "bbox": [110, 100, 150, 160]
#     }
# ]


# for frame_number, obj in enumerate(test_frames):

#     events = detector.process(
#         [obj],
#         timestamp_seconds=frame_number
#     )

#     print(
#         f"Frame {frame_number}: "
#         f"Events generated = {len(events)}"
#     )

#     for event in events:
#         print("INTRUSION:", event)


from ai_engine.rules.intrusion_detector import IntrusionDetector


restricted_zone = [
    (100, 100),
    (200, 100),
    (200, 200),
    (100, 200)
]

detector = IntrusionDetector(restricted_zone)


# Person 3 positions
person_3_outside = {
    "track_id": 3,
    "class_name": "person",
    "bbox": [110, 40, 150, 90]
}

person_3_inside = {
    "track_id": 3,
    "class_name": "person",
    "bbox": [110, 100, 150, 140]
}


# Person 5 positions
person_5_outside = {
    "track_id": 5,
    "class_name": "person",
    "bbox": [210, 120, 240, 170]
}

person_5_inside = {
    "track_id": 5,
    "class_name": "person",
    "bbox": [150, 120, 190, 160]
}


# Simulate consecutive frames
test_frames = [

    # Frame 0: Both outside
    [person_3_outside, person_5_outside],

    # Frame 1: Both enter
    [person_3_inside, person_5_inside],

    # Frame 2: Both remain inside
    [person_3_inside, person_5_inside],

    # Frame 3: Person 5 exits
    [person_3_inside, person_5_outside],

    # Frame 4: Person 5 enters again
    [person_3_inside, person_5_inside]
]


total_events = 0

for frame_number, tracks in enumerate(test_frames):

    events = detector.process(
        tracks,
        timestamp_seconds=frame_number
    )

    total_events += len(events)

    print(
        f"Frame {frame_number}: "
        f"Events generated = {len(events)}"
    )

    for event in events:
        print(
            f"  INTRUSION: Track ID {event['track_id']}"
        )


print("\nTotal intrusion events:", total_events)
