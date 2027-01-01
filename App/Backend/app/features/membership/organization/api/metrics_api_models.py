"""Super-Admin platform metrics API models."""

from flask_restx import fields

from app import api

api.model(
    "MetricSeries",
    {
        "total": fields.Integer(
            description="Sum of all weeks; null if a week is withheld", allow_null=True, example=12
        ),
        "weeks": fields.List(
            fields.Integer(allow_null=True),
            description="Count per week, aligned with the top-level 'weeks'; null means withheld",
            example=[0, 3, 9],
        ),
    },
)

organization_metrics_row_model = api.model(
    "OrganizationMetricsRow",
    {
        "id": fields.String(description="Organization UUID"),
        "name": fields.String(description="Display name", example="Mein Verein e.V."),
        "last_action_week": fields.String(
            description="Monday (UTC) of the newest reported event, logins excluded; null without one",
            example="2026-12-28",
        ),
        "login_class": fields.String(
            description="Logins within 'login_window_days' as a class; this response holds no exact number",
            enum=["0", "1-5", "6-20", ">20"],
        ),
        "metrics": fields.Raw(
            description="MetricSeries per event type",
            example={"item.created": {"total": 12, "weeks": [0, 3, 9]}},
        ),
    },
)

organization_metrics_response = api.model(
    "OrganizationMetrics",
    {
        "weeks": fields.List(
            fields.String,
            description="Mondays (UTC) of the reported weeks, oldest first; the last week is incomplete",
            example=["2026-12-14", "2026-12-21", "2026-12-28"],
        ),
        "min_group_size": fields.Integer(
            description="Customer counts from 1 up to one below this are withheld in this response", example=5
        ),
        "login_window_days": fields.Integer(description="Window of 'login_class'", example=30),
        "organizations": fields.List(fields.Nested(organization_metrics_row_model)),
    },
)
