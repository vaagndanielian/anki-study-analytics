# Honest Metrics Configuration

Configure the addon behavior by adjusting these settings.

## Thresholds

### fast_threshold_ms (default: 1000)
Reviews faster than this (in milliseconds) are considered "cheated" - rapid clicking without genuine study. 1000ms = 1 second.

### cheat_threshold_pct (default: 80)
If more than this percentage of a day's reviews are cheated, the entire day is marked as not honest work.

### spiral_warning_days (default: 4)
Gaps of this many days or more between honest study days trigger a "warning" spiral count.

### spiral_serious_days (default: 7)
Gaps of this many days or more between honest study days trigger a "serious" spiral count.

## Day Exclusions

### exclude_sundays (default: true)
If true, Sundays are excluded from all calculations (treated as planned rest days). Set to false to include Sundays.

## Best Month Selection

### best_month_min_done_rate (default: 85)
When finding the "best month", only consider months with a done rate >= this percentage. If no month meets this threshold, falls back to the month with the highest done rate.

### min_days_for_month (default: 10)
Minimum number of done days required for a month to be considered valid in analysis.

## Display Options

### days_to_display (default: 90)
Number of days to show in the daily reviews chart.

### weeks_in_heatmap (default: 52)
Number of weeks to show in the activity heatmap.

---

## The Honest Metrics Formula

```
Total = Learning + Review - Cheated
```

- **Learning** (type 0): New cards studied for the first time
- **Review** (type 1): Graduated cards with spaced intervals
- **Relearn** (type 2): Failed cards (tracked separately, NOT in Total)
- **Cheated**: Reviews answered in less than 1 second

This formula ensures you see your *actual* study effort, not inflated numbers from rapid clicking.
