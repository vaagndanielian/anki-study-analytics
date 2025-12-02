# Anki Benchmark Analysis

Performance benchmark tool for Anki spaced repetition data. Analyzes study patterns using honest metrics and generates premium PDF reports.

## Quick Start

```bash
# Analyze and generate report
python3 analyze.py
python3 generate_report.py

# View report
open reports/anki_report.pdf
```

## Project Structure

```
anki_analysis/
├── analyze.py           # Core analysis engine
├── generate_report.py   # Premium PDF report generator
├── data/
│   └── collection.anki2 # Anki database
└── reports/
    └── anki_report.pdf  # Generated report
```

## Honest Metrics

```
Total = Learning + Review - Cheated
```

- **Learning** — new cards studied for the first time
- **Review** — graduated cards with spaced intervals
- **Relearn** — failed cards (tracked separately, not in Total)
- **Cheated** — cards answered in <1 second (excluded from Total)

Sundays are excluded from all calculations.

## Analysis Periods

| Period | Description |
|--------|-------------|
| **Baseline** | Jun 2023 → Oct 2025 (fixed benchmark) |
| **Best Month** | Auto-selected: ≥85% done rate, max median |
| **Post-Benchmark** | Auto-detected months after Oct 2025 |

## Console Output

```bash
python3 analyze.py
```

Shows detailed metrics for all periods:
- Activity (days, done days, done rate)
- Medians (total, learning, review, cheated, relearn)
- New cards (max, median per done day)
- Gaps & spirals (max gap, max streak, spiral count)
- Records (max reviews, date)

## PDF Report

```bash
python3 generate_report.py
```

Premium landscape A4 report with:
- Comparison charts (Done Rate, Volume, Consistency)
- Full metrics table
- Modern 2025 minimal design

## Update Data

1. Copy fresh Anki database:
   ```bash
   cp ~/Library/Application\ Support/Anki2/User\ 1/collection.anki2 data/
   ```

2. Regenerate:
   ```bash
   python3 analyze.py
   python3 generate_report.py
   ```

## Dependencies

```bash
pip3 install pandas matplotlib reportlab
```

## Key Concepts

**Done Rate** — percentage of non-Sunday days with ≥1 card reviewed

**Spiral** — gap of ≥3 consecutive zero days (excluding Sundays)

**Best Month Selection** — must have ≥85% done rate, then highest median Total wins

**Fixed Baseline** — always ends Oct 29, 2025; new data only affects post-benchmark periods
