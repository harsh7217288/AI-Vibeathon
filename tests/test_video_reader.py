
from pathlib import Path

from ai_engine.video.video_reader import VideoReader


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

VIDEO_PATH = PROJECT_ROOT / "sample_videos" / "sample_cctv.mp4"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

OUTPUT_DIR.mkdir(exist_ok=True)


def test_video_processing():

    print("\n========== VIDEO READER TEST ==========\n")

    # Test 1: Open video and extract metadata
    print("TEST 1: Opening video...")

    with VideoReader(
        video_path=str(VIDEO_PATH),
        target_width=854,
        target_height=480,
        frame_stride=1
    ) as video:

        metadata = video.get_metadata()

        print("\nVideo Metadata:")
        for key, value in metadata.items():
            print(f"{key}: {value}")

        assert metadata["fps"] > 0
        assert metadata["total_frames"] > 0

        print("\nPASS: Video opened successfully.")

        # Test 2: Extract frames
        print("\nTEST 2: Extracting frames...")

        frame_count = 0
        first_timestamp = None
        last_timestamp = None

        saved_frames = set()

        for item in video.frames():

            frame = item["frame"]
            index = item["frame_index"]
            timestamp = item["timestamp_seconds"]

            frame_count += 1

            if first_timestamp is None:
                first_timestamp = timestamp

            last_timestamp = timestamp

            # Check frame dimensions
            height, width = frame.shape[:2]

            assert width <= 854
            assert height <= 480

            # Save first, middle and last frames
            if index in (0, 275, 549):
                output_path = OUTPUT_DIR / f"frame_{index}.jpg"

                success = __import__("cv2").imwrite(
                    str(output_path), frame
                )

                assert success, f"Could not save {output_path}"

                saved_frames.add(index)

        print(f"Frames extracted: {frame_count}")
        print(f"First timestamp: {first_timestamp:.3f}s")
        print(f"Last timestamp: {last_timestamp:.3f}s")

        assert frame_count == metadata["total_frames"]
        assert abs(first_timestamp) < 0.001
        assert last_timestamp is not None

        print("\nPASS: Frame extraction successful.")
        print("PASS: Frame dimensions valid.")
        print("PASS: Timestamps calculated.")

        assert saved_frames == {0, 275, 549}

    # Test 3: Frame skipping
    print("\nTEST 3: Testing frame skipping...")

    with VideoReader(
        video_path=str(VIDEO_PATH),
        target_width=854,
        target_height=480,
        frame_stride=5
    ) as video:

        skipped_count = 0
        last_index = None

        for item in video.frames():
            skipped_count += 1
            last_index = item["frame_index"]

        expected_count = (
            metadata["total_frames"] + 4
        ) // 5

        print(f"Frames processed: {skipped_count}")
        print(f"Expected frames: {expected_count}")
        print(f"Last processed frame index: {last_index}")

        assert skipped_count == expected_count
        assert last_index == 545

        print("\nPASS: Frame skipping successful.")

    print("\n========== ALL TESTS PASSED ==========\n")


if __name__ == "__main__":
    test_video_processing()
