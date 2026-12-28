"""Identifiers shared by the staging-database test fixtures."""

import uuid

ORG_ID = uuid.UUID("11111111-2222-3333-4444-555555555555")
ORG_SCHEMA = "org_" + str(ORG_ID).replace("-", "_")
