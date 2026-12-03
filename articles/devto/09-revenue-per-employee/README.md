# Revenue per employee at 15 Japanese companies, in Python

Code for the dev.to article *Revenue per employee at 15 Japanese household names — joining two endpoints in 41 lines of Python*.

![Revenue per consolidated employee across 15 Japanese companies](fig1-revenue-v2.png)

## Run

Requires Python 3.9+ (standard library only) and a [ZENITH Code API key](https://zenithcode.net/en/sign-up) (Free plan available).

```sh
export ZENITH_API_KEY=...        # keep it out of your shell history and repositories
python3 articles/devto/09-revenue-per-employee/revenue_per_employee.py                  # the article's 10 codes
python3 articles/devto/09-revenue-per-employee/revenue_per_employee.py 7203 6861 7974   # your own codes
```

For each code the script calls `/stable/income-statement` (`period=annual&limit=1`) and `/stable/workforce`, 1 token each for a successful response, and prints one line per company. It waits 12.5 seconds between companies to stay under the Free plan's 10 requests per minute.

What it handles:

1. **Fiscal year-ends**: it takes each company's latest annual row and checks that `fiscalPeriod` matches across both endpoints instead of hard-coding a month.
2. **Parent vs. consolidated headcount**: revenue and operating income are consolidated, so it divides by `consolidatedEmployees`. It also prints the reporting company's share of the group, because `averageAnnualSalary` covers the reporting company only.
3. **Missing operating income**: some IFRS filers have no operating-income line (`operatingIncome: null`, with a reason in `nullReasons`). The script prints `—` instead of treating it as zero.
4. **Missing data**: HTTP `404` from `/stable/workforce`, an empty list for an unknown code, and non-JPY filings (`nullReason: non_jpy_material`) are reported on one line without crashing.

![Average annual salary at the reporting company vs. consolidated operating profit per employee](fig3-scatter-v2.png)

The two axes above cover different populations: salary is for the reporting company only, operating profit per employee is for the consolidated group. Hitachi's (6501) operating income comes from its earnings release summary; the IFRS income statement in its annual report has no operating-profit line.

Data provided by ZENITH Code (sources: EDINET and company disclosures; processed by ZENITH Code). Accuracy is not warranted, and nothing here is investment advice.
