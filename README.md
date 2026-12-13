# botb-yields

Daily 2-year government bond yields for the BestOfTheBest trading bot.

- `yields.csv` — last 400 days, one row per date: `date,USD,EUR,GBP,JPY,CHF,CAD,AUD` (per cent). Empty cell = no reading that day.
- `history.csv` — everything since 2005 (kept and extended every night).
- `status.txt` — what each source returned on the last run.
- `fetch_yields.py` — the script that builds them (run nightly by a scheduled task).

Sources: FRED (USD), ECB (EUR), Bank of England (GBP), Japan Ministry of Finance (JPY),
Swiss National Bank (CHF — its daily series stopped in July 2025, so CHF is empty for now),
Bank of Canada (CAD), Reserve Bank of Australia (AUD).

The bot reads `https://raw.githubusercontent.com/sammykiiza/botb-yields/master/yields.csv`.
