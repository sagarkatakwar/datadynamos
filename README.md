# London weather: scraping, cleaning and temperature models

Three notebooks from a data hackathon in January 2025 (Envision, team Data Dynamos). They collect a year of London weather, clean it, and try to estimate temperature from wind, pressure and humidity.

The short version of the result: **it doesn't work well, and the first version of this repo said it did.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagram-dark.svg">
  <img src="docs/diagram-light.svg" width="100%" alt="Wind, humidity and pressure readings go into a Random Forest, which estimates the temperature.">
</picture>

## The mistake

The original notebook had `temp` in the input features while also predicting `temp`. The models copied the answer and scored an R² of about 1.0. `reports/round3_models.pdf` is the original hackathon report and still describes those scores as high accuracy. Please ignore that part.

With `temp` removed from the inputs, on a random 20% test split:

| Model | Average error (°C) | R² |
|---|---|---|
| Always guess the average | 5.17 | -0.01 |
| Decision Tree | 5.44 | -0.27 |
| Linear Regression | 4.63 | 0.22 |
| KNN (k=5) | 4.36 | 0.24 |
| Random Forest | 3.83 | 0.40 |

Even 0.40 is generous. A random split puts readings from the same day in both training and test. When I hold out whole blocks of the year instead, the Random Forest drops to an R² of **-0.21**, which is worse than guessing the average.

![Scatter plot of actual against predicted temperature for the Random Forest. The points are spread widely around the perfect-prediction line.](docs/rf_actual_vs_predicted.png)

## Data

1,460 readings, one every 6 hours for all of 2021, scraped from [timeanddate.com](https://www.timeanddate.com/weather/uk/london/historic). The weather data belongs to them.

| Column | Unit |
|---|---|
| `temp` | °C (°F in the raw file) |
| `wind` | mph |
| `baro` | inHg |
| `hum` | % |
| `hour` | start of the 6-hour block: 0, 6, 12 or 18 |

## Notebooks

1. `01_scrape_weather.ipynb` downloads the pages. The output is already in `data/`, so you can skip it. It has not been re-run since January 2025.
2. `02_clean_and_plot.ipynb` cleans the data and draws the plots.
3. `03_predict_temperature.ipynb` trains and compares the models.

## Run it

Tested with Python 3.13.

```
pip install -r requirements.txt
jupyter lab
```

Open the notebooks from the `notebooks/` folder, because the file paths are relative to it.

## What I would do next

- Add the time of year as an input. The models can't currently tell January from July.
- Use the previous readings as inputs, which would make it a real forecast.
- Collect more than one year, and test on a year the model has never seen.

## Credits

This was a team project by Data Dynamos, not my work alone.
