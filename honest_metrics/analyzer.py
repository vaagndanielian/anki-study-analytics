"""
Honest Metrics Analyzer - Core metrics calculation engine.

Formula: Total = Learning + Review - Cheated
- Learning (type 0): New cards
- Review (type 1): Graduated cards
- Relearn (type 2): Failed cards (tracked separately, not in Total)
- Cheated: Reviews < 1000ms (rapid clicking)
"""

from datetime import datetime, timedelta
from collections import defaultdict
from statistics import median
from typing import Dict, List, Optional, Any


# =============================================================================
# DEFAULT CONFIGURATION
# =============================================================================

DEFAULT_CONFIG = {
    'fast_threshold_ms': 1000,       # <1 second = cheating
    'cheat_threshold_pct': 80,       # >=80% cheated = not real work
    'spiral_warning_days': 4,        # Gap warning threshold
    'spiral_serious_days': 7,        # Gap serious threshold
    'exclude_sundays': True,         # Sunday = planned rest day
    'best_month_min_done_rate': 85,  # Minimum % for "stable" month
    'min_days_for_month': 10,        # Minimum done days for valid month
}


# =============================================================================
# DATA LOADING
# =============================================================================

def load_reviews_from_collection(col, start_date: str = None) -> Dict:
    """
    Load review data directly from Anki's collection.

    Args:
        col: Anki collection object (mw.col)
        start_date: Optional start date "YYYY-MM-DD". If None, loads all data.

    Returns:
        dict: {date_str: {'learning': int, 'review': int, 'relearn': int, 'times': [ms]}}
    """
    # Build query
    query = """
        SELECT
            DATE(id/1000, 'unixepoch', 'localtime') as review_date,
            type,
            time
        FROM revlog
        WHERE type IN (0, 1, 2)
    """
    params = []

    if start_date:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        start_ms = int(start_dt.timestamp() * 1000)
        query += " AND id >= ?"
        params.append(start_ms)

    query += " ORDER BY review_date"

    # Execute query
    daily_data = defaultdict(lambda: {'learning': 0, 'review': 0, 'relearn': 0, 'times': []})

    for row in col.db.execute(query, *params):
        review_date = row[0]
        review_type = row[1]
        review_time = row[2]

        if review_type == 0:
            daily_data[review_date]['learning'] += 1
        elif review_type == 1:
            daily_data[review_date]['review'] += 1
        elif review_type == 2:
            daily_data[review_date]['relearn'] += 1

        daily_data[review_date]['times'].append(review_time)

    return dict(daily_data)


def get_date_range(col) -> tuple:
    """
    Get the date range of reviews in the collection.

    Returns:
        tuple: (first_date, last_date) as strings "YYYY-MM-DD"
    """
    first = col.db.scalar("""
        SELECT DATE(MIN(id)/1000, 'unixepoch', 'localtime')
        FROM revlog WHERE type IN (0, 1, 2)
    """)
    last = col.db.scalar("""
        SELECT DATE(MAX(id)/1000, 'unixepoch', 'localtime')
        FROM revlog WHERE type IN (0, 1, 2)
    """)
    return first, last


# =============================================================================
# HONEST METRICS CALCULATION
# =============================================================================

def calculate_honest_metrics(
    daily_data: Dict,
    config: Dict = None,
    start_date: str = None,
    end_date: str = None
) -> List[Dict]:
    """
    Transform raw review data into honest metrics.

    For each day calculates:
        - cheated: count of reviews < fast_threshold_ms
        - cheated_pct: percentage of cheated reviews
        - honest_total: Learning + Review - Cheated
        - is_honest: True if day counts as real work

    Args:
        daily_data: dict from load_reviews_from_collection()
        config: configuration dict (uses DEFAULT_CONFIG if None)
        start_date: optional start date "YYYY-MM-DD"
        end_date: optional end date "YYYY-MM-DD"

    Returns:
        list of dicts with daily metrics
    """
    if config is None:
        config = DEFAULT_CONFIG

    fast_threshold = config.get('fast_threshold_ms', 1000)
    cheat_threshold = config.get('cheat_threshold_pct', 80)
    exclude_sundays = config.get('exclude_sundays', True)

    # Determine date range
    if not daily_data:
        return []

    all_dates = sorted(daily_data.keys())

    if start_date is None:
        start_date = all_dates[0]
    if end_date is None:
        end_date = all_dates[-1]

    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()

    results = []
    current = start

    while current <= end:
        # Skip Sundays if configured
        if exclude_sundays and current.weekday() == 6:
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
            cheated = sum(1 for t in times if t < fast_threshold)
            cheated_pct = (cheated / total_cards * 100) if total_cards > 0 else 0

            # Honest total: Learning + Review - Cheated
            honest_total = learning + review - cheated

            # Is this an honest day?
            is_honest = (honest_total > 0) and (cheated_pct < cheat_threshold)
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
            'weekday': current.weekday(),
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

    return results


# =============================================================================
# GAP AND STREAK ANALYSIS
# =============================================================================

def count_gap_days(d1: datetime.date, d2: datetime.date, exclude_sundays: bool = True) -> int:
    """
    Count gap days between two dates, excluding Sundays if configured.
    """
    raw_gap = (d2 - d1).days - 1

    if not exclude_sundays or raw_gap <= 0:
        return raw_gap

    # Count Sundays in the gap
    sundays_in_gap = 0
    current = d1 + timedelta(days=1)
    while current < d2:
        if current.weekday() == 6:
            sundays_in_gap += 1
        current += timedelta(days=1)

    return raw_gap - sundays_in_gap


def are_consecutive(d1: datetime.date, d2: datetime.date, exclude_sundays: bool = True) -> bool:
    """Check if two dates are consecutive (considering Sunday exclusion)."""
    return count_gap_days(d1, d2, exclude_sundays) == 0


def calculate_gaps(data: List[Dict], config: Dict = None) -> List[Dict]:
    """
    Calculate gaps between honest active days.

    Returns list of gap dicts sorted by length (descending).
    """
    if config is None:
        config = DEFAULT_CONFIG

    exclude_sundays = config.get('exclude_sundays', True)

    honest_days = [d for d in data if d['is_honest']]
    if len(honest_days) < 2:
        return []

    dates = [datetime.strptime(d['date'], "%Y-%m-%d").date() for d in honest_days]

    gaps = []
    for i in range(1, len(dates)):
        gap_days = count_gap_days(dates[i-1], dates[i], exclude_sundays)
        if gap_days > 0:
            gaps.append({
                'days': gap_days,
                'after': honest_days[i-1]['date'],
                'before': honest_days[i]['date']
            })

    return sorted(gaps, key=lambda x: -x['days'])


def calculate_streaks(data: List[Dict], config: Dict = None) -> Dict:
    """
    Calculate streak information.

    Returns dict with longest_streak and current_streak.
    """
    if config is None:
        config = DEFAULT_CONFIG

    exclude_sundays = config.get('exclude_sundays', True)

    honest_days = [d for d in data if d['is_honest']]
    if not honest_days:
        return {'longest_streak': 0, 'current_streak': 0}

    dates = [datetime.strptime(d['date'], "%Y-%m-%d").date() for d in honest_days]

    longest_streak = 1
    current_streak = 1

    for i in range(1, len(dates)):
        if are_consecutive(dates[i-1], dates[i], exclude_sundays):
            current_streak += 1
            longest_streak = max(longest_streak, current_streak)
        else:
            current_streak = 1

    # Check if current streak is still active (last honest day is recent)
    today = datetime.now().date()
    last_honest = dates[-1]
    days_since_last = count_gap_days(last_honest, today, exclude_sundays)

    if days_since_last > 0:
        current_streak = 0  # Streak is broken

    return {
        'longest_streak': longest_streak,
        'current_streak': current_streak
    }


# =============================================================================
# PERIOD ANALYSIS
# =============================================================================

def analyze_period(data: List[Dict], name: str = None, config: Dict = None) -> Optional[Dict]:
    """
    Universal period analysis - works for baseline, months, or any date range.

    Args:
        data: list of daily dicts from calculate_honest_metrics()
        name: display name for this period
        config: configuration dict

    Returns:
        dict with all calculated metrics
    """
    if not data:
        return None

    if config is None:
        config = DEFAULT_CONFIG

    # Basic counts
    all_days = data
    honest_days = [d for d in data if d['is_honest']]

    total_days = len(all_days)
    done_days = len(honest_days)

    if done_days == 0:
        return None

    done_rate = (done_days / total_days * 100) if total_days > 0 else 0

    # Period info
    dates_list = [d['date'] for d in all_days]
    start_date = min(dates_list)
    end_date = max(dates_list)

    # Auto-generate name
    if name is None:
        if total_days > 60:
            start_fmt = datetime.strptime(start_date, "%Y-%m-%d").strftime("%Y %b %d")
            end_fmt = datetime.strptime(end_date, "%Y-%m-%d").strftime("%Y %b %d")
            name = f"{start_fmt} - {end_fmt}"
        else:
            name = start_date[:7]

    # Volume totals
    total_learning = sum(d['learning'] for d in data)
    total_review = sum(d['review'] for d in data)
    total_relearn = sum(d['relearn'] for d in data)
    total_cheated = sum(d['cheated'] for d in data)
    total_honest = sum(d['honest_total'] for d in data if d['honest_total'] > 0)

    # Medians
    all_totals = [d['honest_total'] if d['honest_total'] > 0 else 0 for d in all_days]
    median_all_days = median(all_totals) if all_totals else 0

    honest_totals = [d['honest_total'] for d in honest_days]
    median_done = median(honest_totals) if honest_totals else 0

    all_learning = [d['learning'] for d in all_days]
    median_new_calendar = median(all_learning) if all_learning else 0

    done_learning = [d['learning'] for d in honest_days]
    median_new_done = median(done_learning) if done_learning else 0

    # Gaps and spirals
    gaps = calculate_gaps(data, config)
    longest_gap = gaps[0] if gaps else {'days': 0, 'after': None, 'before': None}

    spiral_warning_days = config.get('spiral_warning_days', 4)
    spiral_serious_days = config.get('spiral_serious_days', 7)

    spirals_warning = len([g for g in gaps if g['days'] >= spiral_warning_days])
    spirals_serious = len([g for g in gaps if g['days'] >= spiral_serious_days])

    # Streaks
    streaks = calculate_streaks(data, config)
    longest_streak = streaks['longest_streak']
    current_streak = streaks['current_streak']

    # Best day
    best_day = max(honest_days, key=lambda x: x['honest_total']) if honest_days else None

    return {
        'name': name,
        'start_date': start_date,
        'end_date': end_date,

        'total_days': total_days,
        'done_days': done_days,
        'done_rate': round(done_rate, 1),
        'median_done': median_done,
        'median_new_done': median_new_done,

        'median_all_days': median_all_days,
        'median_new_calendar': median_new_calendar,

        'total_learning': total_learning,
        'total_review': total_review,
        'total_relearn': total_relearn,
        'total_cheated': total_cheated,
        'total_honest': total_honest,

        'longest_gap': longest_gap,
        'spirals_warning': spirals_warning,
        'spirals_serious': spirals_serious,

        'longest_streak': longest_streak,
        'current_streak': current_streak,

        'best_day': {
            'date': best_day['date'] if best_day else None,
            'total': best_day['honest_total'] if best_day else 0
        }
    }


# =============================================================================
# MONTHLY ANALYSIS
# =============================================================================

def analyze_month(data: List[Dict], year: int, month: int, config: Dict = None) -> Optional[Dict]:
    """
    Analyze a specific month's data.
    """
    month_prefix = f"{year}-{month:02d}"
    month_data = [d for d in data if d['date'].startswith(month_prefix)]

    if not month_data:
        return None

    result = analyze_period(month_data, name=month_prefix, config=config)

    if result is None:
        return None

    result['year'] = year
    result['month'] = month
    result['month_name'] = month_prefix
    result['combined_score'] = round(result['done_rate'] * result['median_done'] / 100, 1)

    return result


def find_best_month(data: List[Dict], config: Dict = None) -> Optional[Dict]:
    """
    Find the best month in the data.

    Selection criteria (consistency first):
        1. Filter months with done_rate >= threshold
        2. From those, select max(median)
        3. Fallback: if no month passes threshold, take highest done_rate
    """
    if config is None:
        config = DEFAULT_CONFIG

    min_done_rate = config.get('best_month_min_done_rate', 85)
    min_days = config.get('min_days_for_month', 10)

    # Get all unique year-month combinations
    months_seen = set()
    for d in data:
        months_seen.add(d['date'][:7])

    # Analyze each month
    month_metrics = []
    for ym in sorted(months_seen):
        year, month = int(ym[:4]), int(ym[5:7])
        metrics = analyze_month(data, year, month, config)
        if metrics and metrics['done_days'] >= min_days:
            month_metrics.append(metrics)

    if not month_metrics:
        return None

    # Consistency first
    stable_months = [m for m in month_metrics if m['done_rate'] >= min_done_rate]

    if stable_months:
        best = max(stable_months, key=lambda x: x['median_done'])
        best['selection_method'] = 'threshold'
    else:
        best = max(month_metrics, key=lambda x: x['done_rate'])
        best['selection_method'] = 'fallback'

    return best


def get_current_month_data(data: List[Dict], config: Dict = None) -> Optional[Dict]:
    """Get metrics for the current month."""
    today = datetime.now()
    return analyze_month(data, today.year, today.month, config)


def get_all_months(data: List[Dict], config: Dict = None) -> List[Dict]:
    """Get metrics for all months in the data."""
    if config is None:
        config = DEFAULT_CONFIG

    min_days = config.get('min_days_for_month', 10)

    months_seen = set()
    for d in data:
        months_seen.add(d['date'][:7])

    results = []
    for ym in sorted(months_seen):
        year, month = int(ym[:4]), int(ym[5:7])
        metrics = analyze_month(data, year, month, config)
        if metrics and metrics['done_days'] >= min_days:
            results.append(metrics)

    return results


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def get_full_analysis(col, config: Dict = None) -> Dict[str, Any]:
    """
    Perform complete analysis on Anki collection.

    Returns dict with:
        - daily_data: raw daily metrics
        - baseline: overall period analysis
        - best_month: best performing month
        - current_month: current month analysis
        - all_months: list of all month analyses
    """
    if config is None:
        config = DEFAULT_CONFIG

    # Load data
    raw_data = load_reviews_from_collection(col)

    if not raw_data:
        return {
            'daily_data': [],
            'baseline': None,
            'best_month': None,
            'current_month': None,
            'all_months': []
        }

    # Calculate honest metrics
    daily_data = calculate_honest_metrics(raw_data, config)

    # Analyze
    baseline = analyze_period(daily_data, name="All Time", config=config)
    best_month = find_best_month(daily_data, config)
    current_month = get_current_month_data(daily_data, config)
    all_months = get_all_months(daily_data, config)

    return {
        'daily_data': daily_data,
        'baseline': baseline,
        'best_month': best_month,
        'current_month': current_month,
        'all_months': all_months
    }
