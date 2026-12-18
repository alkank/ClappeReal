import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from clappereal.combined_math import cover_view, facing_yaw, place_actor, target, track_frames, track_keys  # noqa: E402

CAMERA = {"frames": [{"frame": 0, "position": [0, 0, 1.8], "forward": [0, 1, 0.1], "up": [0, 0, 1], "focal_mm": 20}]}


def _rotate(xy, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return xy[0] * c - xy[1] * s, xy[0] * s + xy[1] * c


class TargetTests(unittest.TestCase):
    def test_target_from_performer(self):
        position, yaw, frame, found = target({"camera": CAMERA, "performer": {
            "frame": 11, "position": [1, 2, 0], "facing": [0, 1, 0]}})
        self.assertEqual(position, (200.0, 100.0, 0.0))
        self.assertAlmostEqual(yaw, 0.0)
        self.assertEqual((frame, found), (11, True))

    def test_target_fallback_in_front_of_camera(self):
        position, yaw, frame, found = target({"camera": CAMERA})
        for got, want in zip(position, (300.0, 0.0, 0.0)):
            self.assertAlmostEqual(got, want, places=4)
        self.assertAlmostEqual(abs(yaw), 180.0)
        self.assertEqual((frame, found), (0, False))


    def test_fallback_uses_the_shots_first_frame(self):
        camera = {"frames": [dict(CAMERA["frames"][0], frame=400)]}
        self.assertEqual(target({"camera": camera})[2], 400)

    def test_malformed_performer_falls_back(self):
        for bad in ({"frame": 3, "position": [1, 2], "facing": [0, 1, 0]}, {"position": [1, 2, 0], "facing": [0, 1, 0]},
                    {"frame": True, "position": [1, 2, 0], "facing": [0, 1, 0]}, [1, 2, 0]):
            self.assertFalse(target({"camera": CAMERA, "performer": bad})[3], bad)

class FacingTests(unittest.TestCase):
    def test_facing_yaw(self):
        self.assertAlmostEqual(facing_yaw((0, 1, 0)), 0.0)
        self.assertAlmostEqual(facing_yaw((-1, 0, 0)), 90.0)


class PlaceActorTests(unittest.TestCase):
    def test_place_actor_compensates_animation_facing(self):
        x, y, yaw = place_actor((500, 200), 0.0, (10, 0), 90.0)
        self.assertAlmostEqual(yaw % 360, 270.0)
        fx, fy = _rotate((10, 0), yaw)
        self.assertAlmostEqual(x + fx, 500.0)
        self.assertAlmostEqual(y + fy, 200.0)

    def test_place_actor_without_turn_moves_only(self):
        self.assertEqual(tuple(round(v, 6) for v in place_actor((100, 50), 30.0, (0, 0), 30.0)), (100.0, 50.0, 0.0))



class CoverViewTests(unittest.TestCase):
    CAMERA = {"sensor_width_mm": 36.0, "sensor_height_mm": 20.25, "frames": [
        {"frame": 0, "focal_mm": 18.0}, {"frame": 11, "focal_mm": 36.0}]}

    def test_field_of_view_from_the_nearest_frames_focal(self):
        fov, _, _ = cover_view(self.CAMERA, 9)  # frame 11 is nearer than 0
        self.assertAlmostEqual(fov, math.degrees(2 * math.atan(36.0 / (2 * 36.0))), places=4)

    def test_image_has_the_sensors_shape(self):
        _, width, height = cover_view(self.CAMERA, 0)
        self.assertEqual((width, height), (1280, 720))


TRACK = {"frame": 3, "position": [1, 3, 0], "facing": [0, -1, 0],
         "track": [{"frame": 3, "position": [1, 3, 1.05]}, {"frame": 40, "position": [1, 2, 1.45]}]}


class TrackTests(unittest.TestCase):
    def test_track_frames(self):
        self.assertEqual(track_frames({"performer": TRACK}), [3, 40])

    def test_no_track_without_two_points(self):
        one = dict(TRACK, track=TRACK["track"][:1])
        self.assertEqual(track_frames({"performer": one}), [])
        self.assertEqual(track_frames({"performer": {k: v for k, v in TRACK.items() if k != "track"}}), [])
        self.assertEqual(track_frames({}), [])

    def test_keys_put_the_animation_shoulders_on_the_track(self):
        shoulders = {3: (10.0, 0.0, 60.0), 40: (30.0, 5.0, 140.0)}  # actor at the origin, yaw 0; seated, then up
        keys = track_keys({"performer": TRACK}, 90.0, shoulders)
        self.assertEqual([k[0] for k in keys], [3, 40])
        for (frame, x, y, z), point in zip(keys, TRACK["track"]):
            hx, hy = _rotate(shoulders[frame][:2], 90.0)
            ux, uy = point["position"][1] * 100, point["position"][0] * 100  # scene (x, y) -> Unreal (y, x)
            self.assertAlmostEqual(x + hx, ux, places=4)
            self.assertAlmostEqual(y + hy, uy, places=4)
            self.assertAlmostEqual(z + shoulders[frame][2], point["position"][2] * 100, places=4)

    def test_keys_agree_with_place_actor(self):
        x, y, _ = place_actor((300.0, 100.0), 0.0, (12.0, -4.0), 0.0)
        keys = track_keys({"performer": TRACK}, 0.0, {3: (12.0, -4.0, 105.0), 40: (0.0, 0.0, 145.0)})
        self.assertAlmostEqual(keys[0][1], x, places=4)
        self.assertAlmostEqual(keys[0][2], y, places=4)
        self.assertAlmostEqual(keys[0][3], 0.0, places=4)


if __name__ == "__main__":
    unittest.main()
