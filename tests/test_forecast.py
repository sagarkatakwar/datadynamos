"""Run from the repo root:  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from evaluate import TEST_START, split  # noqa: E402
from features import Normals, make_inputs, same_hour_before  # noqa: E402


def made_up_weather(start="2022-12-01", hours=24 * 60):
    rng = np.random.default_rng(1)
    index = pd.date_range(start, periods=hours, freq="h", name="time")
    return pd.DataFrame({
        "temp_c": 10 + 5 * np.sin(2 * np.pi * index.hour / 24) + rng.normal(0, 1, hours),
        "humidity_pct": rng.uniform(40, 100, hours),
        "pressure_hpa": rng.normal(1015, 8, hours),
        "wind_kmh": rng.uniform(0, 40, hours),
        "wind_from_deg": rng.uniform(0, 360, hours),
        "cloud_pct": rng.uniform(0, 100, hours),
    }, index=index)


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.df = made_up_weather()
        self.normals = Normals(self.df["temp_c"])

    def test_inputs_never_see_the_future(self):
        # The first version of this project failed exactly here: the answer was in the inputs.
        now = self.df.index[700]
        changed = self.df.copy()
        changed.loc[changed.index > now] = 999.0
        for ahead in (3, 24, 30, 120):
            before, _ = make_inputs(self.df, ahead, self.normals)
            after, _ = make_inputs(changed, ahead, self.normals)
            pd.testing.assert_frame_equal(before[:now], after[:now])

    def test_same_hour_is_the_latest_known_match(self):
        temp = pd.Series(np.arange(200.0), pd.date_range("2023-01-01", periods=200, freq="h"))
        self.assertEqual(same_hour_before(temp, 3).iloc[100], 100 + 3 - 24)
        self.assertEqual(same_hour_before(temp, 24).iloc[100], 100)
        self.assertEqual(same_hour_before(temp, 30).iloc[100], 100 + 30 - 48)

    def test_training_answers_stay_out_of_the_test_years(self):
        ahead = 48
        inputs, _ = make_inputs(self.df, ahead, self.normals)
        train, test = split(self.df, inputs, self.df["temp_c"].shift(-ahead), ahead)
        last_answer = self.df.index[train][-1] + pd.Timedelta(hours=ahead)
        self.assertLess(last_answer, TEST_START)
        self.assertGreaterEqual(self.df.index[test][0], TEST_START)
        self.assertFalse((train & test).any())

    def test_west_wind_is_positive(self):
        self.df["wind_from_deg"], self.df["wind_kmh"] = 270.0, 10.0
        inputs, _ = make_inputs(self.df, 3, self.normals)
        self.assertAlmostEqual(inputs["wind_from_west"].iloc[50], 10.0)

    def test_normals_learn_the_daily_swing(self):
        times = pd.date_range("2022-12-10", periods=24, freq="h")
        error = np.abs(self.normals.at(times) - (10 + 5 * np.sin(2 * np.pi * times.hour / 24)))
        self.assertLess(error.max(), 1.0)


if __name__ == "__main__":
    unittest.main()
