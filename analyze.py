#!/usr/bin/env python3
"""
Anki Benchmark Analyzer
Extracts review data from Anki database and calculates honest metrics.

Honest Metrics Formula:
    Total = Learning + Review - Cheated
    (Relearn excluded to avoid double-counting, Cheated excluded for data quality)

Honest Day Criteria:
    - honest_total > 0 (did real work)
    - cheated_pct < 80% (not just rapid clicking)
"""

import os
import sqlite3
from datetime import datetime, date, timedelta
from collections import defaultdict
from statistics import median, quantiles

# =============================================================================
# CONFIGURATION
# =============================================================================

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

# Database path
DB_PATH = os.path.join(PROJECT_ROOT, 'data', 'collection.anki2')

# Benchmark period - USMLE Step 2 preparation
BENCHMARK_START = "2023-06-11"
BENCHMARK_END = "2025-10-29"  # End of data in database snapshot

# Thresholds
FAST_THRESHOLD_MS = 1000      # <1 second = cheating (rapid clicking)
CHEAT_THRESHOLD_PCT = 80      # >=80% cheated = fake day (not real work)

# Spiral thresholds
SPIRAL_WARNING_DAYS = 4       # >=4 days gap = warning
SPIRAL_SERIOUS_DAYS = 7       # >=7 days gap = serious spiral

# Excluded days
EXCLUDE_SUNDAYS = True        # Sunday = planned day off (weekday 6)

# =============================================================================
# DATA LOADING
# =============================================================================

def load_from_db(db_path=None):
    """
    Load review data from Anki SQLite database.

    Returns dict: {date_str: {'learning': int, 'review': int, 'relearn': int, 'times': [ms]}}

    Filters:
        - type IN (0, 1, 2): Learning, Review, Relearn only
        - Excludes type 3 (Filtered/Cram) and type 4 (Manual)
        - Date >= BENCHMARK_START
    """
    if db_path is None:
        db_path = DB_PATH

    print(f"Loading data from: {db_path}")

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Convert start date to milliseconds timestamp
    start_date = datetime.strptime(BENCHMARK_START, "%Y-%m-%d")
    start_ms = int(start_date.timestamp() * 1000)

    query = """
    SELECT
        DATE(id/1000, 'unixepoch', 'localtime') as review_date,
        type,
        time
    FROM revlog
    WHERE id >= ?
    AND type IN (0, 1, 2)
    ORDER BY review_date
    """

    cursor.execute(query, (start_ms,))

    # Group by date
    daily_data = defaultdict(lambda: {'learning': 0, 'review': 0, 'relearn': 0, 'times': []})

    for row in cursor.fetchall():
        review_date = row[0]
        review_type = row[1]
        review_time = row[2]  # milliseconds

        if review_type == 0:
            daily_data[review_date]['learning'] += 1
        elif review_type == 1:
            daily_data[review_date]['review'] += 1
        elif review_type == 2:
            daily_data[review_date]['relearn'] += 1

        daily_data[review_date]['times'].append(review_time)

    conn.close()

    print(f"Loaded {len(daily_data)} days with reviews")
    return dict(daily_data)


def calculate_honest_metrics(daily_data, end_date=None):
    """
    Transform raw data into honest metrics.

    For each day calculates:
        - cheated: count of reviews < FAST_THRESHOLD_MS
        - cheated_pct: percentage of cheated reviews
        - honest_total: Learning + Review - Cheated
        - is_honest: True if day counts as real work

    Honest Day Criteria:
        - honest_total > 0
        - cheated_pct < CHEAT_THRESHOLD_PCT (80%)

    Excluded days:
        - Sundays (if EXCLUDE_SUNDAYS = True)

    Args:
        daily_data: dict from load_from_db()
        end_date: optional end date string "YYYY-MM-DD". If None, uses latest date in data.

    Returns list of dicts with complete date range (excluding Sundays).
    """
    print("Calculating honest metrics...")

    start = datetime.strptime(BENCHMARK_START, "%Y-%m-%d").date()

    # Use provided end_date or find latest date in data
    if end_date:
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    else:
        # Find latest date in data
        if daily_data:
            latest = max(daily_data.keys())
            end = datetime.strptime(latest, "%Y-%m-%d").date()
        else:
            end = datetime.strptime(BENCHMARK_END, "%Y-%m-%d").date()

    results = []
    sundays_skipped = 0
    current = start

    while current <= end:
        # Skip Sundays if configured
        if EXCLUDE_SUNDAYS and current.weekday() == 6:
            sundays_skipped += 1
            current += timedelta(days=1)
            continue

        date_str = current.strftime("%Y-%m-%d")

        if date_str in daily_data:
            data = daily_data[date_str]
            learning = data['learning']
            review = data['review']
            relearn = data['relearn']
            times = data['times']
            total_cards = len(times)

            # Count fast reviews (cheated)
            cheated = sum(1 for t in times if t < FAST_THRESHOLD_MS)
            cheated_pct = (cheated / total_cards * 100) if total_cards > 0 else 0

            # Honest total: Learning + Review - Cheated
            honest_total = learning + review - cheated

            # Is this an honest day? (real work, not just clicking)
            is_honest = (honest_total > 0) and (cheated_pct < CHEAT_THRESHOLD_PCT)
        else:
            learning = 0
            review = 0
            relearn = 0
            cheated = 0
            cheated_pct = 0
            honest_total = 0
            total_cards = 0
            is_honest = False

        results.append({
            'date': date_str,
            'learning': learning,
            'review': review,
            'relearn': relearn,
            'cheated': cheated,
            'cheated_pct': round(cheated_pct, 1),
            'total_cards': total_cards,
            'honest_total': honest_total,
            'is_honest': is_honest
        })

        current += timedelta(days=1)

    honest_count = sum(1 for d in results if d['is_honest'])
    if EXCLUDE_SUNDAYS:
        print(f"Generated {len(results)} days ({honest_count} done days, {sundays_skipped} Sundays excluded)")
    else:
        print(f"Generated {len(results)} days ({honest_count} done days)")
    return results


# =============================================================================
# ANALYSIS
# =============================================================================

def count_gap_days(d1, d2):
    """
    Count gap days between two dates, excluding Sundays if configured.

    Returns number of "missing" days between d1 and d2.
    Sat -> Mon with Sunday excluded = 0 gap (consecutive).
    """
    raw_gap = (d2 - d1).days - 1

    if not EXCLUDE_SUNDAYS or raw_gap <= 0:
        return raw_gap

    # Count Sundays in the gap
    sundays_in_gap = 0
    current = d1 + timedelta(days=1)
    while current < d2:
        if current.weekday() == 6:  # Sunday
            sundays_in_gap += 1
        current += timedelta(days=1)

    return raw_gap - sundays_in_gap


def are_consecutive(d1, d2):
    """
    Check if two dates are consecutive (considering Sunday exclusion).

    Sat -> Mon is consecutive if Sundays are excluded.
    """
    return count_gap_days(d1, d2) == 0


def calculate_gaps(data):
    """
    Calculate gaps between honest active days.

    Returns list of gap dicts sorted by length (descending).
    """
    honest_days = [d for d in data if d['is_honest']]
    dates = [datetime.strptime(d['date'], "%Y-%m-%d") for d in honest_days]

    gaps = []
    for i in range(1, len(dates)):
        gap_days = count_gap_days(dates[i-1], dates[i])
        if gap_days > 0:
            gaps.append({
                'days': gap_days,
                'after': honest_days[i-1]['date'],
                'before': honest_days[i]['date']
            })

    return sorted(gaps, key=lambda x: -x['days'])


def analyze_period(data, name=None):
    """
    Universal period analysis - works for baseline, months, or any date range.

    Args:
        data: list of daily dicts from calculate_honest_metrics()
        name: display name for this period (e.g., "Baseline", "2023-08", "Nov 2025")

    Returns:
        dict with all calculated metrics (unified structure)
    """
    if not data:
        return None

    # ==========================================================================
    # BASIC COUNTS
    # ==========================================================================
    all_days = data
    honest_days = [d for d in data if d['is_honest']]

    total_days = len(all_days)
    done_days = len(honest_days)

    if done_days == 0:
        return None

    # Done rate (% of days with honest work)
    done_rate = (done_days / total_days * 100) if total_days > 0 else 0

    # ==========================================================================
    # PERIOD INFO
    # ==========================================================================
    dates_list = [d['date'] for d in all_days]
    start_date = min(dates_list)
    end_date = max(dates_list)

    # Auto-generate name if not provided
    if name is None:
        if total_days > 60:  # Long period
            start_fmt = datetime.strptime(start_date, "%Y-%m-%d").strftime("%Y %b %d")
            end_fmt = datetime.strptime(end_date, "%Y-%m-%d").strftime("%Y %b %d")
            name = f"{start_fmt} -> {end_fmt}"
        else:  # Short period (likely a month)
            name = start_date[:7]  # "YYYY-MM"

    # ==========================================================================
    # VOLUME TOTALS
    # ==========================================================================
    total_learning = sum(d['learning'] for d in data)
    total_review = sum(d['review'] for d in data)
    total_relearn = sum(d['relearn'] for d in data)
    total_cheated = sum(d['cheated'] for d in data)
    total_honest = sum(d['honest_total'] for d in data if d['honest_total'] > 0)

    # ==========================================================================
    # MEDIANS
    # ==========================================================================
    # Median (all days) - including zeros
    all_totals = [d['honest_total'] if d['honest_total'] > 0 else 0 for d in all_days]
    median_all_days = median(all_totals) if all_totals else 0

    # Median (done days only) - PRIMARY METRIC FOR COMPARISON
    honest_totals = [d['honest_total'] for d in honest_days]
    median_done = median(honest_totals) if honest_totals else 0

    # ==========================================================================
    # NEW CARDS (Learning) - medians
    # ==========================================================================
    # Median new cards (calendar days) - including zeros
    all_learning = [d['learning'] for d in all_days]
    median_new_calendar = median(all_learning) if all_learning else 0

    # Median new cards (done days) - PRIMARY METRIC FOR COMPARISON
    done_learning = [d['learning'] for d in honest_days]
    median_new_done = median(done_learning) if done_learning else 0

    # ==========================================================================
    # GAPS AND SPIRALS
    # ==========================================================================
    gaps = calculate_gaps(data)

    # Longest gap
    longest_gap = gaps[0] if gaps else {'days': 0, 'after': None, 'before': None}

    # Spiral counts
    spirals_warning = len([g for g in gaps if g['days'] >= SPIRAL_WARNING_DAYS])
    spirals_serious = len([g for g in gaps if g['days'] >= SPIRAL_SERIOUS_DAYS])

    # ==========================================================================
    # STREAKS (considering Sunday exclusion)
    # ==========================================================================
    dates = [datetime.strptime(d['date'], "%Y-%m-%d") for d in honest_days]

    longest_streak = 0
    current_streak = 1
    if len(dates) > 1:
        for i in range(1, len(dates)):
            if are_consecutive(dates[i-1], dates[i]):
                current_streak += 1
                longest_streak = max(longest_streak, current_streak)
            else:
                current_streak = 1
        longest_streak = max(longest_streak, current_streak)
    elif len(dates) == 1:
        longest_streak = 1

    # ==========================================================================
    # BEST DAY
    # ==========================================================================
    best_day = max(honest_days, key=lambda x: x['honest_total']) if honest_days else None

    # ==========================================================================
    # RETURN UNIFIED STRUCTURE
    # ==========================================================================
    return {
        # Identity
        'name': name,
        'start_date': start_date,
        'end_date': end_date,

        # Core metrics (for bars comparison)
        'total_days': total_days,
        'done_days': done_days,
        'done_rate': round(done_rate, 1),
        'median_done': median_done,          # PRIMARY: median cards per done day
        'median_new_done': median_new_done,  # PRIMARY: median new cards per done day

        # Secondary medians
        'median_all_days': median_all_days,
        'median_new_calendar': median_new_calendar,

        # Volume totals (for detailed reports)
        'total_learning': total_learning,
        'total_review': total_review,
        'total_relearn': total_relearn,
        'total_cheated': total_cheated,
        'total_honest': total_honest,

        # Gaps & Spirals
        'longest_gap': longest_gap,
        'spirals_warning': spirals_warning,
        'spirals_serious': spirals_serious,

        # Streaks
        'longest_streak': longest_streak,

        # Records
        'best_day': {
            'date': best_day['date'] if best_day else None,
            'total': best_day['honest_total'] if best_day else 0
        }
    }


def analyze_anki(data):
    """
    Analyze full benchmark period (fixed: BENCHMARK_START to BENCHMARK_END).

    Filters data to only include days within the benchmark period,
    so baseline metrics remain stable as new data is added.
    """
    # Filter data to benchmark period only
    benchmark_data = [d for d in data if d['date'] <= BENCHMARK_END]
    return analyze_period(benchmark_data, name="Baseline")


# =============================================================================
# MONTHLY ANALYSIS
# =============================================================================

def analyze_month(data, year, month):
    """
    Analyze a specific month's data.

    Args:
        data: list of daily dicts from calculate_honest_metrics()
        year: int
        month: int (1-12)

    Returns:
        dict with month metrics (unified structure) or None if no data
    """
    # Filter data for this month
    month_prefix = f"{year}-{month:02d}"
    month_data = [d for d in data if d['date'].startswith(month_prefix)]

    if not month_data:
        return None

    # Use universal analyzer
    result = analyze_period(month_data, name=month_prefix)

    if result is None:
        return None

    # Add month-specific fields for convenience
    result['year'] = year
    result['month'] = month
    result['month_name'] = month_prefix

    # Combined score for best month selection
    result['combined_score'] = round(result['done_rate'] * result['median_done'] / 100, 1)

    return result


# Best month selection threshold
BEST_MONTH_MIN_DONE_RATE = 85  # Minimum done rate % for "stable" month


def find_best_month(data, start_date=None, end_date=None):
    """
    Find the best month within a date range.

    Selection criteria (consistency first):
        1. Filter months with done_rate >= 85%
        2. From those, select max(median)
        3. Fallback: if no month passes 85%, take highest done_rate

    Args:
        data: list of daily dicts from calculate_honest_metrics()
        start_date: optional start date string "YYYY-MM-DD" (default: BENCHMARK_START)
        end_date: optional end date string "YYYY-MM-DD" (default: BENCHMARK_END)

    Returns:
        dict with best month metrics
    """
    # Default to benchmark period
    if start_date is None:
        start_date = BENCHMARK_START
    if end_date is None:
        end_date = BENCHMARK_END

    # Filter data to date range
    filtered_data = [
        d for d in data
        if start_date <= d['date'] <= end_date
    ]

    # Get all unique year-month combinations in range
    months_seen = set()
    for d in filtered_data:
        year_month = d['date'][:7]  # "YYYY-MM"
        months_seen.add(year_month)

    # Analyze each month
    month_metrics = []
    for ym in sorted(months_seen):
        year, month = int(ym[:4]), int(ym[5:7])
        # Only analyze days within our filtered range
        month_data = [d for d in filtered_data if d['date'].startswith(ym)]
        if not month_data:
            continue

        metrics = analyze_month(filtered_data, year, month)
        if metrics and metrics['done_days'] >= 10:  # Minimum 10 done days for valid month
            month_metrics.append(metrics)

    if not month_metrics:
        return None

    # Consistency first: filter by minimum done rate threshold
    stable_months = [m for m in month_metrics if m['done_rate'] >= BEST_MONTH_MIN_DONE_RATE]

    if stable_months:
        # From stable months, pick highest median (volume)
        best = max(stable_months, key=lambda x: x['median_done'])
        best['selection_method'] = 'threshold'  # Passed 85% threshold
    else:
        # Fallback: no month passed threshold, take highest done_rate
        best = max(month_metrics, key=lambda x: x['done_rate'])
        best['selection_method'] = 'fallback'  # Best available

    return best


# =============================================================================
# REPORTING
# =============================================================================

def print_report(metrics, best_month=None):
    """Print Anki analysis report to console."""
    print("\n" + "=" * 60)
    print(f"ANKI BENCHMARK REPORT ({metrics['name'].upper()})")
    print("=" * 60)

    print(f"\nPeriod: {metrics['start_date']} -> {metrics['end_date']}")
    print(f"Calendar days: {metrics['total_days']}")

    # -------------------------------------------------------------------------
    failed_days = metrics['total_days'] - metrics['done_days']
    failed_rate = 100 - metrics['done_rate']

    print(f"\n--- ACTIVITY ---")
    print(f"Done days:     {metrics['done_days']} ({metrics['done_rate']}%)")
    print(f"Failed days:   {failed_days} ({failed_rate:.1f}%)")
    print(f"Longest streak: {metrics['longest_streak']} days")

    # -------------------------------------------------------------------------
    print(f"\n--- MEDIANS ---")
    print(f"Median (calendar days): {metrics['median_all_days']} cards")
    print(f"Median (done days):     {metrics['median_done']} cards")

    # -------------------------------------------------------------------------
    print(f"\n--- NEW CARDS (Learning) ---")
    print(f"Median (calendar days): {metrics['median_new_calendar']} cards")
    print(f"Median (done days):     {metrics['median_new_done']} cards")

    # -------------------------------------------------------------------------
    print(f"\n--- GAPS & SPIRALS ---")
    print(f"Longest gap:      {metrics['longest_gap']['days']} days (after {metrics['longest_gap']['after']})")
    print(f"Spirals (>=4d):   {metrics['spirals_warning']} (warning)")
    print(f"Spirals (>=7d):   {metrics['spirals_serious']} (serious)")

    # -------------------------------------------------------------------------
    print(f"\n--- RECORDS ---")
    if metrics['best_day']['date']:
        print(f"Best day: {metrics['best_day']['total']} cards ({metrics['best_day']['date']})")

    print("\n" + "=" * 60)

    # =========================================================================
    # BEST MONTH (from benchmark period only)
    # =========================================================================
    if best_month:
        print("\n" + "=" * 60)
        print(f"BEST MONTH: {best_month['name']}")
        print("=" * 60)

        # Show selection method
        method = best_month.get('selection_method', 'unknown')
        if method == 'threshold':
            print(f"(Selected: >={BEST_MONTH_MIN_DONE_RATE}% done rate, max median)")
        else:
            print(f"(Fallback: no month passed {BEST_MONTH_MIN_DONE_RATE}%, highest done rate)")

        print(f"\nDone rate:       {best_month['done_rate']}% ({best_month['done_days']}/{best_month['total_days']} days)")
        print(f"Median (done):   {best_month['median_done']} cards")
        print(f"Median new:      {best_month['median_new_done']} cards")
        print(f"Longest streak:  {best_month['longest_streak']} days")
        print("\n" + "=" * 60)


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    # Load raw data from database
    raw_data = load_from_db()

    # Calculate honest metrics
    daily_metrics = calculate_honest_metrics(raw_data)

    # Analyze baseline
    metrics = analyze_anki(daily_metrics)

    # Find best month
    best_month = find_best_month(daily_metrics)

    # Print report
    print_report(metrics, best_month)
