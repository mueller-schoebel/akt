"""Prometheus metrics endpoint for the Flask backend.

Exposes `GET /metrics` (Prometheus text exposition format) via
`prometheus-flask-exporter`: default HTTP request-count/latency histograms
grouped by route, plus whatever custom business counters/histograms are
imported anywhere in the app (see `app/core/metrics/business_metrics.py`).

`/metrics` carries no authentication — acceptable only because it is never
exposed beyond the Docker Compose network it runs in (see the monitoring
overlay once it exists); never publish this port to the public internet.

`prometheus_client`'s default registry is per-process. Any deployment that
scrapes this endpoint with more than one Gunicorn worker (`GUNICORN_WORKERS`
in `App/Backend/Dockerfile`) will only see whichever worker happened to
answer the scrape, silently under-counting — set `GUNICORN_WORKERS=1` for
any environment where `/metrics` is actually scraped.
"""

from flask import Flask
from prometheus_flask_exporter import PrometheusMetrics


def init_metrics(app: Flask) -> PrometheusMetrics:
    """Attach a Prometheus `/metrics` endpoint to the Flask app.

    Args:
        app: The Flask application instance to instrument.

    Returns:
        PrometheusMetrics: The exporter instance.
    """
    return PrometheusMetrics(app)
