"""Turn hourly weather into inputs for a forecast made at one hour, for a later hour."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PAST_HOURS = (1, 2, 3, 6, 12, 24)


def load(path=ROOT / "data" / "london_hourly.csv"):
    return pd.read_csv(path, parse_dates=["time"]).set_index("time")


class Normals:
    """The usual temperature for each date and hour, learned from the training years only.

    Two yearly and two daily waves, plus their products so that the daily swing can be
    bigger in summer than in winter.
    """

    def __init__(self, temp):
        waves = self._waves(temp.index)
        self.weights = np.linalg.lstsq(waves, temp.to_numpy(), rcond=None)[0]

    @staticmethod
    def _waves(times):
        year = 2 * np.pi * (times.dayofyear.to_numpy() - 1 + times.hour.to_numpy() / 24) / 365.25
        day = 2 * np.pi * times.hour.to_numpy() / 24
        yearly = [np.ones(len(times))] + [f(k * year) for k in (1, 2) for f in (np.sin, np.cos)]
        daily = [np.ones(len(times))] + [f(k * day) for k in (1, 2) for f in (np.sin, np.cos)]
        return np.column_stack([a * b for a in yearly for b in daily])

    def at(self, times):
        return self._waves(times) @ self.weights


def same_hour_before(temp, ahead):
    """The latest known reading taken at the same time of day as the target hour."""
    days = -(-ahead // 24)
    return temp.shift(24 * days - ahead)


def make_inputs(df, ahead, normals):
    """One row per hour in df. Every column is known at that hour. Returns (inputs, groups)."""
    now = df.index
    target = now + pd.Timedelta(hours=ahead)
    anomaly = df["temp_c"] - normals.at(now)

    recent = {"now": anomaly}
    recent |= {f"{h}h_ago": anomaly.shift(h) for h in PAST_HOURS}
    recent["day_mean"] = anomaly.rolling(24).mean()
    recent["same_hour"] = same_hour_before(anomaly, ahead)

    pressure = {
        "pressure": df["pressure_hpa"] - 1015,
        "pressure_3h": df["pressure_hpa"].diff(3),
        "pressure_24h": df["pressure_hpa"].diff(24),
    }
    angle = np.deg2rad(df["wind_from_deg"])
    wind = {
        "wind_from_west": -df["wind_kmh"] * np.sin(angle),
        "wind_from_north": df["wind_kmh"] * np.cos(angle),
        "wind": df["wind_kmh"],
    }
    sky = {"humidity": df["humidity_pct"], "cloud": df["cloud_pct"],
           "cloud_day_mean": df["cloud_pct"].rolling(24).mean()}

    year = 2 * np.pi * target.dayofyear.to_numpy() / 365.25
    hour = 2 * np.pi * target.hour.to_numpy() / 24
    season = {"year_sin": np.sin(year), "year_cos": np.cos(year),
              "hour_sin": np.sin(hour), "hour_cos": np.cos(hour)}

    groups = {"recent": recent, "pressure": pressure, "wind": wind, "sky": sky, "season": season}
    table = pd.DataFrame({name: col for g in groups.values() for name, col in g.items()}, index=now)
    return table, {g: list(cols) for g, cols in groups.items()}
