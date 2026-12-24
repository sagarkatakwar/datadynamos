"""Write docs/results.js, the numbers behind the results page.

Uses the same data, split and model settings as notebooks/03_predict_temperature.ipynb.
Run from the repo root:  python scripts/export_page_data.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, train_test_split
from sklearn.neighbors import KNeighborsRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeRegressor

ROOT = Path(__file__).resolve().parent.parent
FEATURES = ["date", "year", "wind", "baro", "hum", "hour"]
KNN_FEATURES = ["wind", "baro", "hum", "hour"]


def forest():
    return RandomForestRegressor(n_estimators=100, random_state=42)


def score(y, pred):
    return {"mae": round(mean_absolute_error(y, pred), 2), "r2": round(r2_score(y, pred), 2)}


df = pd.read_csv(ROOT / "data" / "weather_london_cleaned.csv")
X, y = df[FEATURES], df["temp"]
day = pd.to_datetime(df["date_id"], unit="ms").dt.strftime("%Y-%m-%d")

# 1. The five models on one random 20% test split
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
scaler = StandardScaler().fit(X_train)
knn_scaler = StandardScaler().fit(X_train[KNN_FEATURES])
models = []
for name, model, cols, sc in [
    ("Random forest", forest(), FEATURES, scaler),
    ("KNN", KNeighborsRegressor(n_neighbors=5), KNN_FEATURES, knn_scaler),
    ("Linear regression", LinearRegression(), FEATURES, scaler),
    ("Always guess the average", DummyRegressor(), FEATURES, scaler),
    ("Decision tree", DecisionTreeRegressor(random_state=42), FEATURES, scaler),
]:
    model.fit(sc.transform(X_train[cols]), y_train)
    models.append({"name": name, **score(y_test, model.predict(sc.transform(X_test[cols])))})

# 2. The random forest on every reading, held out at random or in blocks of about 73 days
tests, daily = {}, {"day": list(day.unique()), "actual": list(y.groupby(day).mean().round(1))}
for key, cv in {"random": KFold(5, shuffle=True, random_state=42), "blocks": KFold(5)}.items():
    pred, guess = np.zeros(len(df)), np.zeros(len(df))
    for train, test in cv.split(X):
        pred[test] = forest().fit(X.iloc[train], y.iloc[train]).predict(X.iloc[test])
        guess[test] = y.iloc[train].mean()
    tests[key] = {"model": score(y, pred), "average": score(y, guess)}
    daily[key] = list(pd.Series(pred).groupby(day).mean().round(1))

# 3. The KNN training readings, so the page can run the same model in the browser
train = X_train.index.sort_values()
knn = {
    "mean": [round(v, 6) for v in knn_scaler.mean_],
    "scale": [round(v, 6) for v in knn_scaler.scale_],
    "rows": [[day[i], *(float(df.at[i, c]) for c in KNN_FEATURES), float(y[i])] for i in train],
}

out = {"models": models, "tests": tests, "daily": daily, "knn": knn}
(ROOT / "docs" / "results.js").write_text(
    "// Made by scripts/export_page_data.py. Do not edit by hand.\nconst RESULTS = "
    + json.dumps(out, separators=(",", ":")) + ";\n", encoding="utf-8", newline="\n")
print(json.dumps({"models": models, "tests": tests}, indent=1))
print("ranges", df[KNN_FEATURES].describe().loc[["min", "max", "mean"]].round(2).to_dict())
