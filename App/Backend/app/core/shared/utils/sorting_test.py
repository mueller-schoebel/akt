"""Tests for the shared server-side sorting helper (AT-225)."""

from sqlalchemy import select

from app.core.shared.utils.sorting import apply_sort
from app.features.membership.customer.domain.models import Customer
from app.features.membership.donator.domain.models import Donator

FIELDS = {"city": Donator.city, "name": (Donator.name, Donator.city)}


def _order_by_sql(stmt) -> str:
    compiled = str(stmt.compile(compile_kwargs={"literal_binds": True}))
    return compiled.split("ORDER BY", 1)[1].strip()


def test_appends_primary_key_as_final_tiebreaker_asc():
    stmt = apply_sort(select(Donator), FIELDS, "city", "asc", default=Donator.name)

    assert _order_by_sql(stmt).endswith("donators.id ASC")


def test_appends_primary_key_as_final_tiebreaker_desc():
    stmt = apply_sort(select(Donator), FIELDS, "city", "desc", default=Donator.name)

    assert _order_by_sql(stmt).endswith("donators.id DESC")


def test_tiebreaker_follows_tuple_columns_and_default():
    by_tuple = apply_sort(select(Donator), FIELDS, "name", "asc", default=Donator.name)
    by_default = apply_sort(select(Donator), FIELDS, None, None, default=Donator.name)

    assert _order_by_sql(by_tuple).endswith(
        "donators.city ASC NULLS LAST, donators.id ASC"
    )
    assert _order_by_sql(by_default).endswith(
        "donators.name ASC NULLS LAST, donators.id ASC"
    )


def test_default_that_is_already_the_primary_key_is_not_duplicated():
    stmt = apply_sort(select(Donator), FIELDS, None, None, default=Donator.id)

    assert _order_by_sql(stmt).count("donators.id") == 1


def test_nulls_sort_last_in_both_directions():
    asc = apply_sort(select(Donator), FIELDS, "city", "asc", default=Donator.name)
    desc = apply_sort(select(Donator), FIELDS, "city", "desc", default=Donator.name)

    assert "donators.city ASC NULLS LAST" in _order_by_sql(asc)
    assert "donators.city DESC NULLS LAST" in _order_by_sql(desc)


def test_tiebreaker_uses_the_selected_entity_of_the_statement():
    stmt = apply_sort(select(Customer), {}, None, None, default=Customer.last_name)

    assert _order_by_sql(stmt).endswith("customer.id ASC")
