"""Publication thresholds for pooled company figures.

The SQL migration repeats these numbers. tests/test_migration.py checks that the
two copies match. Raise them together, never only in the app.
"""

MIN_POOLED_JOBS = 5
MIN_DISTINCT_NOTARIES = 3
# A figure is withheld when one notary logged more than half of the pooled jobs.
MAX_LARGEST_NOTARY_SHARE = 0.50
DAY_BUCKET = 5
PCT_BUCKET = 5
