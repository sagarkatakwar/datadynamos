# London temperature forecast

A small model that predicts London's temperature from 3 hours to 5 days ahead, using only what one weather station could measure. I wanted to know how far ahead that is still useful.

The answer is nearly three days. For the same hour tomorrow it is off by 1.71 °C on average. Up to 69 hours ahead it clearly beats the best simple rule I tried. After that, the lead is too small to trust.

**[Open the results page](https://sagarkatakwar.github.io/london-weather-prediction/)** to pick any day in 2023 or 2024 and compare the forecast with what happened, or see [my other projects](https://sagarkatakwar.github.io).

[![Tests](https://github.com/sagarkatakwar/london-weather-prediction/actions/workflows/tests.yml/badge.svg)](https://github.com/sagarkatakwar/london-weather-prediction/actions/workflows/tests.yml)

![Pipeline: temperature, pressure, wind, humidity and cloud, and the date become 22 columns. 40 gradient boosting models predict the difference from the usual temperature, which is added back to give the forecast.](docs/pipeline.svg)

*Figure 1. How a forecast is made. The models only learn how far the temperature will be from usual for that date and hour, and the usual value is added back at the end. The small plots are one week of real data and one test forecast with typical error.*

## Results

![Average error by hours ahead for the model and three simple rules. The model is lowest, and the lines nearly meet after three days.](results/error-by-hours-ahead.png)

Average error in °C on 2023 and 2024, which the model never saw:

| Hours ahead | My model | Fading difference | Same as yesterday | Usual for the date |
|---|---|---|---|---|
| 3 | **0.65** | 0.89 | 2.02 | 2.48 |
| 12 | **1.40** | 1.79 | 2.02 | 2.48 |
| 24 | **1.71** | 1.87 | 2.02 | 2.47 |
| 48 | **2.10** | 2.23 | 2.58 | 2.48 |
| 72 | 2.29 | 2.33 | 2.82 | 2.47 |
| 120 | 2.38 | 2.41 | 3.07 | 2.47 |

"Fading difference" takes how unusual the temperature is now and lets that shrink over time. It is the hardest rule to beat, so I judge the model against it. Bold means the 95% range of the lead stays above zero when I resample whole weeks.

Removing one group of inputs at a time shows what helps. For 24 hours ahead, losing the recent temperatures adds 0.33 °C to the error, pressure adds 0.11 and wind adds 0.07. Humidity and cloud only matter for the next few hours. The full table is in `results/ablation.csv`.

It is worst from November to March. The five biggest misses were all days when the temperature jumped or dropped quickly. On 24 November 2024 it said 5.6 °C and the real value was 15.3 °C. The model only knows about one place, so it can't see a front coming.

## How it works

1. `src/download_data.py` gets hourly temperature, humidity, pressure, wind and cloud for 2015 to 2024.
2. `src/features.py` works out the usual temperature for each date and hour from the training years, then describes the current weather as a difference from that.
3. `src/evaluate.py` trains one gradient boosting model for each forecast time on 2015 to 2022 and tests it on 2023 and 2024. I chose the settings on 2022 before running the test years.

## What went wrong first

This started as a team project at the Envision data hackathon in January 2025. It scraped a year of readings and tried to estimate the temperature from wind, pressure and humidity.

The original notebook had `temp` in the inputs while also predicting `temp`. The models copied the answer and scored an R² of about 1.0. `docs/reports/round3_models.pdf` still describes those scores as high accuracy, so please ignore that part.

With `temp` removed, the best model was a Random Forest with an average error of 3.83 °C on a random split. On whole blocks of the year it hadn't seen, it was off by 5.93 °C, and always guessing the average was off by 6.22 °C. The three notebooks and the [first results page](https://sagarkatakwar.github.io/london-weather-prediction/first-version.html) are still here.

`tests/test_forecast.py` now changes all the future weather and checks that no input moves. I planted a leak to make sure the test fails when it should.

## Run it

Tested with Python 3.13.

```
pip install -r requirements.txt
python src/download_data.py
python src/evaluate.py
python -m unittest discover tests
```

The download and the evaluation take about a minute and a half each. The full data file is not in the repo, but `data/london_hourly_sample.csv` shows the format.

## Files

| File | What it does |
|---|---|
| `src/download_data.py` | Gets the weather data |
| `src/features.py` | Turns it into the 22 inputs |
| `src/evaluate.py` | Trains and tests the models, and writes the tables in `results/` |
| `tests/test_forecast.py` | Checks that no input uses future weather |
| `notebooks/` | The first version, kept as it was |
| `docs/` | The results page, Figure 1 and the hackathon reports |

## Limits

- The data is ERA5, a reconstruction on a grid of about 25 km. It is not a thermometer in London.
- ERA5 is published days late, so this is a test on past weather and not a live forecast.
- I haven't compared it with a professional forecast. I expect it would lose.

## Credits and license

[Weather data by Open-Meteo.com](https://open-meteo.com/), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), based on ERA5 from the Copernicus Climate Change Service. I renamed the columns and joined the years into one file.

The 2021 readings used by the first version were scraped from [timeanddate.com](https://www.timeanddate.com/weather/uk/london/historic) and belong to them.

There is no license for the code yet, so please ask me before reusing it.
