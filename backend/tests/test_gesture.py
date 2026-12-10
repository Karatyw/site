import unittest
from unittest.mock import patch
from gesture import classify, calibrate_update

class GestureTests(unittest.TestCase):
    def classify_flags(self, flags, vertical=0):
        lm = [(0.0, 0.0)] * 21
        with patch("gesture._finger_extended", side_effect=lambda lm, f, h, p: f in flags), patch("gesture._pinch_ratio", return_value=1), patch("gesture._thumb_vertical_ratio", return_value=vertical):
            return classify(lm, "Right").name

    def test_thumb_up(self):
        self.assertEqual(self.classify_flags({"thumb"}, 0.6), "THUMBS_UP")

    def test_thumb_down(self):
        self.assertEqual(self.classify_flags({"thumb"}, -0.6), "THUMBS_DOWN")

    def test_ily(self):
        self.assertEqual(self.classify_flags({"thumb", "index", "pinky"}), "ILY")

    def test_rock(self):
        self.assertEqual(self.classify_flags({"index", "pinky"}), "ROCK")

    def test_fist(self):
        self.assertEqual(self.classify_flags(set()), "FIST")

    def test_thumb_calibration(self):
        with patch("gesture._thumb_vertical_ratio", return_value=0.8):
            p = calibrate_update({}, "THUMBS_UP", [])
            self.assertAlmostEqual(p["thumb_up_thr"], 0.4)

if __name__ == "__main__":
    unittest.main()
