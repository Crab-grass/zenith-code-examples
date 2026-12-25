# Lining up Japanese company forecasts with actual results, in Python

Code for the dev.to article *Japanese companies publish their own forecasts. Here is how to line them up with actuals*.

![Operating income forecasts and actual results for Canon, Shimano, Makita, Casio and ASICS](five-companies.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/16-forecast-vs-actual/forecast_vs_actual.py             # 7751 7309 6586 6952 7936
python3 articles/devto/16-forecast-vs-actual/forecast_vs_actual.py 7203 6758   # your own codes
```

For each company the script calls `/stable/earnings-forecast` and `/stable/income-statement` once (1 token each), then joins each forecast to the fiscal year it targets. It waits 6.5 seconds between requests to stay under the Free plan's 10 requests per minute.

To rerun without calling the API, save your own responses as `raw/<code>-fc.json` and `raw/<code>-is.json`, then add `--from-dir raw`. API responses are not included in this repository.

What it handles:

- Forecasts are matched by `forecastFiscalPeriod`, not by the period of the report that carries them.
- A year without a start-of-year row prints `no start-of-year row`. The next forecast is not treated as the start.
- The percentage is skipped when the forecast is missing, zero or negative, or when the accounting standard changed between forecast and result.
- A code with no forecast rows is skipped with a reason; one `429` is retried after `Retry-After`.
