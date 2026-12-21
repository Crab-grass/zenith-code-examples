# Company-wide R&D totals for Japanese companies, in Python

Code for the dev.to article *Japan's income statements don't always show R&D. Here is how to get the total as JSON*.

![R&D total as a share of revenue for eight Japanese companies](rd-share.png)

## Run

Requires Python 3.9+, `requests` (`pip install requests`) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/13-rd-totals/rd_totals.py                  # the eight companies in the article
python3 articles/devto/13-rd-totals/rd_totals.py 7203 6758        # your own codes
```

For each company the script calls `/stable/income-statement` once (`period=annual`, `limit=2`, 1 token) and prints the R&D line on the income statement, the company-wide total, its share of revenue, and where the total came from. It waits 6.5 seconds between requests to stay under the Free plan's 10 requests per minute.

What it handles:

- A missing R&D line prints `—` and a total that could not be confirmed prints `not available`. Neither is treated as zero.
- An unknown code prints `no data` instead of crashing; one `429` is retried after `Retry-After`.
