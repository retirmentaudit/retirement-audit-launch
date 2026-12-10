"""Publication thresholds for pooled company figures.

The SQL migration repeats these numbers. tests/test_migration.py checks that
the two copies match. Raise them together, never only in the app.
"""

MIN_POOLED_JOBS = 10
MIN_DISTINCT_NOTARIES = 5
# More than 25% from one notary withholds the figure. Exactly 25% still publishes.
MAX_LARGEST_NOTARY_SHARE = 0.25
MIN_PAID_JOBS = 3
POOL_WINDOW_MONTHS = 24
DAY_BUCKET = 5
PCT_BUCKET = 5
NAME_MAX_LENGTH = 60
RESPONSE_EMAIL_DAILY_LIMIT = 3
MIN_ACCOUNT_AGE_DAYS = 7
MIN_JOBS_BEFORE_POOL = 3
DAILY_SIGNUP_CAP = 50
