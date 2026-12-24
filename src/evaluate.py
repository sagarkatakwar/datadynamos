"""Test the forecast on 2023 and 2024 and save every number the README and web page use.

Run from the repo root:  python src/evaluate.py
Training uses 2015 to 2022. The model settings were chosen on 2022 before this test was run.
"""
import json

import matplotlib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from features import ROOT, Normals, load, make_inputs, same_hour_before

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

TEST_START = pd.Timestamp("2023-01-01")
HOURS_AHEAD = range(3, 121, 3)
ABLATION_HOURS = (3, 12, 24, 48, 72)
SIMPLE = ["same as now", "same as yesterday", "usual for the date", "fading difference"]
RESULTS = ROOT / "results"


def new_model():
    return HistGradientBoostingRegressor(
        max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=200, random_state=0)


def split(df, inputs, target, ahead):
    """Training rows whose target is before the test years, and rows made inside them."""
    known = inputs.notna().all(axis=1) & target.notna()
    train = known & (df.index + pd.Timedelta(hours=ahead) < TEST_START)
    return train, known & (df.index >= TEST_START)


def forecasts(df, normals, ahead, drop=()):
    """The model and the simple rules, for every hour of the test years."""
    inputs, groups = make_inputs(df, ahead, normals)
    target = df["temp_c"].shift(-ahead)
    usual = pd.Series(normals.at(df.index + pd.Timedelta(hours=ahead)), df.index)
    train, test = split(df, inputs, target, ahead)
    columns = [c for c in inputs if not any(c in groups[g] for g in drop)]
    model = new_model().fit(inputs.loc[train, columns], (target - usual)[train])

    # Today's difference from normal, shrunk by how much of it usually survives.
    anomaly = inputs["now"]
    keep = (anomaly * (target - usual))[train].sum() / (anomaly[train] ** 2).sum()
    return pd.DataFrame({
        "actual": target[test],
        "model": usual[test] + model.predict(inputs.loc[test, columns]),
        "same as now": df["temp_c"][test],
        "same as yesterday": same_hour_before(df["temp_c"], ahead)[test],
        "usual for the date": usual[test],
        "fading difference": usual[test] + keep * anomaly[test],
    }), groups


def gain_range(table, rival, rng, draws=1000):
    """95% range for how much smaller the model's error is, resampling whole weeks."""
    gain = (table[rival] - table["actual"]).abs() - (table["model"] - table["actual"]).abs()
    weeks = gain.groupby((gain.index - gain.index[0]).days // 7).agg(["sum", "count"]).to_numpy()
    picks = rng.integers(0, len(weeks), (draws, len(weeks)))
    means = weeks[picks, 0].sum(axis=1) / weeks[picks, 1].sum(axis=1)
    return np.percentile(means, [2.5, 97.5])


def main():
    df = load()
    normals = Normals(df["temp_c"][: TEST_START - pd.Timedelta(hours=1)])
    rng = np.random.default_rng(0)
    rows, tables = [], {}
    for ahead in HOURS_AHEAD:
        table, groups = forecasts(df, normals, ahead)
        tables[ahead] = table
        errors = table.drop(columns="actual").sub(table["actual"], axis=0).abs().mean()
        best = errors[SIMPLE].idxmin()
        low, high = gain_range(table, best, rng)
        rows.append({"hours_ahead": ahead, **errors.round(3), "best_simple": best,
                     "gain": round(errors[best] - errors["model"], 3),
                     "gain_low": round(low, 3), "gain_high": round(high, 3)})
    by_hour = pd.DataFrame(rows)
    by_hour.to_csv(RESULTS / "error-by-hours-ahead.csv", index=False, lineterminator="\n")

    ablation = []
    for ahead in ABLATION_HOURS:
        full = by_hour.set_index("hours_ahead").at[ahead, "model"]
        row = {"hours_ahead": ahead, "all inputs": full}
        for group in groups:
            table, _ = forecasts(df, normals, ahead, drop=(group,))
            row[f"without {group}"] = round((table["model"] - table["actual"]).abs().mean(), 3)
        ablation.append(row)
    ablation = pd.DataFrame(ablation)
    ablation.to_csv(RESULTS / "ablation.csv", index=False, lineterminator="\n")

    day = tables[24]
    error = day["model"] - day["actual"]
    when = day.index + pd.Timedelta(hours=24)
    months = pd.DataFrame({"average_error": error.abs().groupby(when.month).mean(),
                           "bias": error.groupby(when.month).mean()}).round(2)
    months.to_csv(RESULTS / "error-by-month-24h.csv", index_label="month", lineterminator="\n")
    worst = day.assign(error=error, day=when.date)
    worst = worst.loc[worst.groupby("day")["error"].apply(lambda e: e.abs().idxmax())]
    worst = worst.reindex(worst["error"].abs().sort_values(ascending=False).index).head(10)
    worst = worst[["day", "actual", "model", "error"]].round(1)
    worst.to_csv(RESULTS / "worst-days-24h.csv", index=False, lineterminator="\n")

    export_page(df, normals, by_hour, tables, ablation, months, worst)
    draw(by_hour)
    print(by_hour[by_hour.hours_ahead.isin([3, 6, 12, 24, 48, 72, 96, 120])].to_string(index=False))
    print(ablation.to_string(index=False), months.T.to_string(), sep="\n")
    print(worst.to_string(index=False))


def export_page(df, normals, by_hour, tables, ablation, months, worst):
    """Forecasts made at 6 am each day, in tenths of a degree, for docs/index.html."""
    made = pd.date_range(TEST_START + pd.Timedelta(hours=6), tables[120].index[-1], freq="D")
    tenths = lambda values: [int(round(v * 10)) for v in values]  # noqa: E731
    grid = pd.date_range(TEST_START - pd.Timedelta(hours=18), df.index[-1], freq="3h")
    out = {
        "hours": list(HOURS_AHEAD),
        "errors": {c: [round(v, 2) for v in by_hour[c]] for c in ["model", *SIMPLE]},
        "gain": by_hour[["gain", "gain_low", "gain_high"]].round(2).to_numpy().tolist(),
        "ablation": {c: ablation[c].round(2).tolist() for c in ablation},
        "months": months["average_error"].tolist(),
        "worst": [[str(d), a, m] for d, a, m in worst[["day", "actual", "model"]].to_numpy()[:5]],
        "firstDay": str(made[0].date()),
        "gridStart": grid[0].isoformat(),
        "actual": tenths(df["temp_c"].reindex(grid)),
        "usual": tenths(normals.at(grid)),
        "forecast": [tenths(tables[a].at[t, "model"] for a in HOURS_AHEAD) for t in made],
    }
    (ROOT / "docs" / "forecast.js").write_text(
        "// Made by src/evaluate.py. Do not edit by hand.\nconst FORECAST = "
        + json.dumps(out, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")


def draw(by_hour):
    colours = {"model": "#b8500f", "same as yesterday": "#59636e", "usual for the date": "#8c959f",
               "fading difference": "#0f766e"}
    names = {"model": "My model"}
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    for column, colour in colours.items():
        ax.plot(by_hour["hours_ahead"], by_hour[column], color=colour,
                lw=2.6 if column == "model" else 1.8, label=names.get(column, column.capitalize()))
    ax.set(xlabel="Hours ahead", ylabel="Average error, °C", ylim=(0, None), xlim=(0, 120),
           xticks=range(0, 121, 24))
    ax.grid(axis="y", color="#e4e8ec")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(RESULTS / "error-by-hours-ahead.png", facecolor="white")


if __name__ == "__main__":
    main()
