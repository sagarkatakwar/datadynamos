"""Download ten years of hourly London weather from Open-Meteo.

Run from the repo root:  python src/download_data.py
Weather data by Open-Meteo.com (CC BY 4.0), based on ERA5.
"""
import csv
import gzip
import io
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
YEARS = range(2015, 2025)
URL = "https://archive-api.open-meteo.com/v1/archive?"
COLUMNS = {
    "temperature_2m": "temp_c",
    "relative_humidity_2m": "humidity_pct",
    "pressure_msl": "pressure_hpa",
    "wind_speed_10m": "wind_kmh",
    "wind_direction_10m": "wind_from_deg",
    "cloud_cover": "cloud_pct",
}


def fetch_year(year, tries=4):
    query = urllib.parse.urlencode({
        "latitude": 51.5074, "longitude": -0.1278,
        "start_date": f"{year}-01-01", "end_date": f"{year}-12-31",
        "hourly": ",".join(COLUMNS), "models": "era5", "timezone": "GMT",
        "format": "csv",
    })
    request = urllib.request.Request(URL + query, headers={"Accept-Encoding": "gzip"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=45) as reply:
                body = reply.read()
                if reply.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
            break
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    # The first lines describe the location. The table starts at "time,".
    text = body.decode("utf-8")
    rows = list(csv.reader(io.StringIO(text[text.index("time,"):])))
    hours = (366 if year % 4 == 0 else 365) * 24
    if len(rows) - 1 != hours:
        raise ValueError(f"{year}: expected {hours} hours, got {len(rows) - 1}")
    return rows[1:]


def main():
    with ThreadPoolExecutor(3) as pool:
        years = list(pool.map(fetch_year, YEARS))
    rows = [row for year in years for row in year]
    path = DATA / "london_hourly.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["time", *COLUMNS.values()])
        writer.writerows(rows)
    print(f"{len(rows)} hours saved to {path.name}")


if __name__ == "__main__":
    main()
