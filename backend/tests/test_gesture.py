import unittest
from unittest.mock import patch
from gesture import rule, classify, calibrate_update

class GestureTests(unittest.TestCase):
    def test_all_rules(self):
        cases = {
            "OPEN_PALM": [1,1,1,1,1,1,0],
            "FIST": [0,0,0,0,0,1,0],
            "THUMBS_UP": [1,0,0,0,0,1,1],
            "THUMBS_DOWN": [1,0,0,0,0,1,-1],
            "PEACE": [0,1,1,0,0,1,0],
            "OK": [0,0,1,1,1,0.1,0],
            "ROCK": [0,1,0,0,1,1,0],
            "SHAKA": [1,0,0,0,1,1,0],
            "ILY": [1,1,0,0,1,1,0],
            "POINT": [0,1,0,0,0,1,0],
        }
        for name, vector in cases.items():
            with self.subTest(name=name):
                self.assertEqual(rule(vector), name)

    def test_calibration(self):
        vector = [1,1,1,0,0,1,0]
        with patch("gesture.features", return_value=vector):
            profile = {}
            for _ in range(22):
                profile = calibrate_update(profile, "PEACE", None)
            self.assertEqual(profile["PEACE"]["count"],22)
            self.assertEqual(classify(None,profile).name,"PEACE")
            self.assertEqual(profile["PEACE"]["vector"],vector)
