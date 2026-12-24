# Adding up Japanese segment revenue without double-counting, in Python

Code for the dev.to article *How to add up Japanese segment revenue in Python without double-counting*.

![Three ways to sum segment revenue for Yamaha, FUJIFILM, Seiko Epson and Brother](three-ways.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/15-segment-revenue/segment_revenue.py             # 7951 4901 6724 6448
python3 articles/devto/15-segment-revenue/segment_revenue.py 7203 6758   # your own codes
```

For each company the script calls `/stable/segments` and `/stable/income-statement` once (1 token each), adds the business and adjustment rows, and checks the result against consolidated revenue. It waits 6.5 seconds between requests to stay under the Free plan's 10 requests per minute.

To rerun without calling the API, save your own responses as `raw/<code>-segments.json` and `raw/<code>-is.json`, then add `--from-dir raw`. API responses are not included in this repository.

What it handles:

- Rows are chosen by `role` and `isTotal`, not by label text.
- The allowed gap is one reporting unit per business row, to absorb rounding. A larger gap prints the difference and skips the company.
- A missing adjustment row prints `none`, and a `null` value stops the check. Neither is treated as zero.
- An unknown code prints `no data` instead of crashing; one `429` is retried after `Retry-After`.
