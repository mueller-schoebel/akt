"""Custom Prometheus counters/histograms for domain (business) events.

These use the same label vocabulary as the structured log `event`/
`error_code` fields (see `app/core/config/logging.py` and
`app/core/config/constants.py`) so a Grafana panel and a Splunk search can
ask the same question about the same failure mode. Kept separate from the
default HTTP request metrics `app/core/config/metrics.py` exposes via
`prometheus-flask-exporter` — those cover generic request rate/latency,
these cover domain-specific outcomes (draw runs, logins, API errors).
"""

from prometheus_client import Counter, Histogram

draw_runs_total = Counter(
    "tombola_draw_runs_total",
    "Total draw executions, by year and result (success or an error_code).",
    ["year", "result"],
)

draw_duration_seconds = Histogram(
    "tombola_draw_duration_seconds",
    "Time spent executing a draw run, by year.",
    ["year"],
)

login_attempts_total = Counter(
    "tombola_login_attempts_total",
    "Total login attempts, by principal type and result (success or an error_code).",
    ["principal_type", "result"],
)

api_errors_total = Counter(
    "tombola_api_errors_total",
    "Total API error responses, by error_code.",
    ["error_code"],
)
