# Monte Carlo Planner

**A financial "what-if" simulator that runs on a Raspberry Pi.** Instead of one guess ("7% a year, so I'll have £X"), it runs thousands of possible market paths and shows the realistic range of outcomes, plus the chance of hitting your target.

![Monte Carlo Planner](docs/screenshot.png)

## What it does

- **Fan chart** of 10th, 25th, median, 75th and 90th percentile outcomes over time
- **Chance of hitting a target** by a chosen year (e.g. "£250k within 5 years")
- **Nominal or today's money**, so inflation doesn't flatter the numbers
- **One-off events**: bonuses in, house deposits out, and a warning if any path runs out of money
- **Save scenarios and compare them** on the *same* random market paths, so the difference you see comes from your choices, not luck
- **Fully offline**: no cloud, no accounts, no chart libraries. Your numbers never leave the Pi.

## How it works

```mermaid
flowchart LR
    A[Scenario inputs<br/>browser form] -->|JSON| B[app.py<br/>Flask API]
    B --> C[model.py<br/>NumPy Monte Carlo]
    C -->|percentiles, probabilities| B
    B --> D[SVG charts<br/>in the browser]
    B <--> E[(data/scenarios.json)]
```

Each month, every simulated portfolio gets a random log-normal return based on its equity / bond / cash mix (with correlations between them), then that month's contribution and any one-off events are added. 5,000 paths × 10 years takes well under a second.

| File | What it does |
|---|---|
| `planner/model.py` | The simulation engine (pure NumPy, fully unit tested) |
| `planner/app.py` | Flask API: simulate, save, compare |
| `planner/storage.py` | Saves named scenarios to `data/scenarios.json` |
| `planner/templates/index.html` | The dashboard, with hand-drawn SVG charts |

## Setup (Raspberry Pi OS)

```bash
git clone https://github.com/<your-username>/montecarlo-planner.git
cd montecarlo-planner
./scripts/install.sh
```

This creates a Python environment, starts the planner as a background service, and adds a **Monte Carlo Planner** icon to the desktop. Or open `http://localhost:8002`.

To use it from your phone or laptop on the same network:

```bash
.venv/bin/python -m planner.app --host 0.0.0.0
```

## Tests

```bash
.venv/bin/python -m pytest
```

The tests check the maths against cases with known answers (zero volatility = plain compound growth), plus validation and the API.

## Assumptions and limits

- Default long-run assumptions: equities 7% ± 16%, bonds 3.5% ± 6%, cash 3% ± 0.5%, all editable.
- Returns are random but independent month to month; real markets have fatter tails and regimes, so treat the 10th percentile as "bad", not "worst".
- It models a single pot. It doesn't model tax wrappers, pension tax relief or mortgage interest (yet).
- It's a planning tool, not financial advice.

## Roadmap

- [ ] Mortgage module: overpaying vs investing, with real interest savings
- [ ] Pension tax relief and ISA vs pension split
- [ ] Historical "replay" mode using real market returns
- [ ] Plain-English summary of results from a small local LLM

## Licence

MIT
