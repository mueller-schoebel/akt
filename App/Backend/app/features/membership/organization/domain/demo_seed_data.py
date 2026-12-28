# MAX_LINES_IGNORE - Approved exemption for setup/data scripts (mirrors scripts/seed.py)
"""Reusable, org-session-aware sample-data seeding (AT-152 Task 3).

Extracted from ``scripts/seed.py``'s ``seed_donators``/``seed_items``/
``seed_blocks``/``seed_customers``/``seed_winning_numbers`` (and, as a
necessary supporting dependency, ``seed_year``): those functions predate
AT-150 Plan B's org-session migration and touched the old global
``db.session``/bare ``Model.query`` pattern directly. Every function here
takes an explicit ``session: Session`` parameter instead, so the exact same
realistic German sample data (donators, prizes, blocks, customers, winning
numbers) can be seeded into any org-scoped session — the dev-only `flask
seed` CLI command (``scripts/seed.py``, still passing ``db.session``
explicitly) and the demo-org creation path (AT-152 Task 4, passing a
dedicated ``get_org_session`` session) share this one source of truth for
"what sample data looks like" instead of drifting copies.

This module intentionally has no ``click``/console-output dependency —
that's a CLI-only concern that stays in ``scripts/seed.py``, which prints
its own progress messages around calling these functions so `flask seed`'s
existing dev console output is completely unchanged.
"""

from typing import cast

from sqlalchemy.orm import Session

from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.tombola.draw.domain.draw_algorithm import DrawAlgorithm
from app.features.tombola.draw.domain.draw_queries import (
    blocks_for_year,
    items_for_year,
)
from app.features.tombola.draw.domain.draw_service import execute_and_persist_draw
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def seed_year(session: Session, year: int) -> YearMetadata:
    """Create the year metadata for a seed run.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.
        year: The tombola year to create metadata for.

    Returns:
        The created YearMetadata.
    """
    year_metadata = YearMetadata(
        year=year,
        highest_ticket_number=200,
        max_double_winners=10,
        max_triple_winners=5,
    )
    session.add(year_metadata)
    session.commit()

    return year_metadata


def seed_donators(session: Session) -> list[Donator]:
    """Create the sample set of 10 German business donators.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.

    Returns:
        The created Donator rows, in insertion order.
    """
    donators_data = [
        {
            "name": "Metzgerei Schmidt",
            "email": "schmidt@metzgerei.example",
            "phone": "+49 89 1234567",
        },
        {
            "name": "Bäckerei Müller",
            "email": "mueller@baeckerei.example",
            "phone": "+49 89 2345678",
        },
        {
            "name": "Elektro Wagner",
            "email": "wagner@elektro.example",
            "phone": "+49 89 3456789",
        },
        {"name": "Blumen Huber", "email": "huber@blumen.example", "phone": "+49 89 4567890"},
        {
            "name": "Buchhandlung Scholz",
            "email": "scholz@buchhandlung.example",
            "phone": "+49 89 5678901",
        },
        {
            "name": "Weingut Hofmann",
            "email": "hofmann@weingut.example",
            "phone": "+49 89 6789012",
        },
        {
            "name": "Sport Fischer",
            "email": "fischer@sport.example",
            "phone": "+49 89 7890123",
        },
        {
            "name": "Kosmetik Weber",
            "email": "weber@kosmetik.example",
            "phone": "+49 89 8901234",
        },
        {
            "name": "Restaurant Adler",
            "email": "info@adler.example",
            "phone": "+49 89 9012345",
        },
        {
            "name": "Reisebüro Sommer",
            "email": "sommer@reisen.example",
            "phone": "+49 89 0123456",
        },
    ]

    donators = []
    for data in donators_data:
        donator = Donator(name=data["name"], email=data["email"], phone=data["phone"])
        session.add(donator)
        donators.append(donator)

    session.commit()
    return donators


def seed_items(session: Session, year: int, donators: list[Donator]) -> list[Item]:
    """Create the sample set of 20 items (prizes), some block-only, some date-restricted.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.
        year: The tombola year the items belong to.
        donators: The Donator rows created by :func:`seed_donators`, indexed
            by the ``donator`` field in this function's internal sample data.

    Returns:
        The created Item rows, in insertion order.
    """
    items_data = [
        # Standard items (no date restrictions)
        {"name": "Gutschein Metzgerei 25€", "qty": 5, "price": 25.0, "donator": 0},
        {"name": "Gutschein Bäckerei 20€", "qty": 5, "price": 20.0, "donator": 1},
        {"name": "Elektro-Gutschein 50€", "qty": 3, "price": 50.0, "donator": 2},
        {"name": "Blumenstrauß Deluxe", "qty": 8, "price": 35.0, "donator": 3},
        {"name": "Buchgutschein 30€", "qty": 6, "price": 30.0, "donator": 4},
        # Items with date restrictions (early days)
        {
            "name": "Adventskalender Premium",
            "qty": 10,
            "price": 18.0,
            "donator": 1,
            "min": 1,
            "max": 10,
        },
        {
            "name": "Nikolaus-Paket",
            "qty": 5,
            "price": 22.0,
            "donator": 0,
            "min": 5,
            "max": 10,
        },
        # Items with date restrictions (mid period)
        {
            "name": 'Weinpaket "Winterzauber"',
            "qty": 4,
            "price": 45.0,
            "donator": 5,
            "min": 10,
            "max": 20,
        },
        {
            "name": "Wellness-Gutschein 60min",
            "qty": 3,
            "price": 60.0,
            "donator": 7,
            "min": 12,
            "max": 18,
        },
        # Items with date restrictions (late days)
        {
            "name": "Weihnachtsessen für 2",
            "qty": 2,
            "price": 100.0,
            "donator": 8,
            "min": 20,
            "max": 24,
        },
        {
            "name": "Silvester-Party-Paket",
            "qty": 3,
            "price": 55.0,
            "donator": 8,
            "min": 22,
            "max": 24,
        },
        # Items for blocks (will be assigned to blocks later)
        {"name": "Massage 60min", "qty": 6, "price": 50.0, "donator": 7},
        {"name": "Gesichtspflege-Set", "qty": 6, "price": 40.0, "donator": 7},
        {"name": "Restaurant-Gutschein 50€", "qty": 8, "price": 50.0, "donator": 8},
        {"name": "Wein Rotwein Premium", "qty": 8, "price": 28.0, "donator": 5},
        {"name": "Fitness-Set", "qty": 10, "price": 65.0, "donator": 6},
        {"name": "Laufschuhe", "qty": 10, "price": 85.0, "donator": 6},
        # More standard items
        {"name": "Kino-Karten 2er Set", "qty": 15, "price": 24.0, "donator": 9},
        {"name": "Reisegutschein 100€", "qty": 2, "price": 100.0, "donator": 9},
        {"name": "Schmuck-Gutschein 75€", "qty": 3, "price": 75.0, "donator": 7},
    ]

    items: list[Item] = []
    for data in items_data:
        item = Item(
            name=data["name"],
            quantity=data["qty"],
            unit_price=data["price"],
            raffle_start_day=data.get("min", 1),
            raffle_end_day=data.get("max", 24),
            year=year,
            donator_id=donators[cast(int, data["donator"])].id,
        )
        session.add(item)
        items.append(item)

    session.commit()
    return items


def seed_blocks(session: Session, items: list[Item]) -> list[Block]:
    """Create the sample set of 3 blocks with item assignments.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.
        items: The Item rows created by :func:`seed_items`, indexed by the
            ``idx`` field in this function's internal sample data.

    Returns:
        The created Block rows, in insertion order.
    """
    blocks_data = [
        {
            "name": "Wellness-Paket Komplett",
            "notes": "Massage + Gesichtspflege",
            "start_day": 5,
            "end_day": 15,
            "items": [
                {"idx": 11, "qty": 3},  # Massage
                {"idx": 12, "qty": 3},  # Facial Care
            ],
        },
        {
            "name": "Gourmet-Abend für 2",
            "notes": "Restaurant + Wein",
            "start_day": 10,
            "end_day": 20,
            "items": [
                {"idx": 13, "qty": 4},  # Restaurant Voucher
                {"idx": 14, "qty": 4},  # Wine
            ],
        },
        {
            "name": "Sport & Fitness Komplett",
            "notes": "Fitness-Set + Laufschuhe",
            "start_day": 1,
            "end_day": 24,
            "items": [
                {"idx": 15, "qty": 5},  # Fitness Set
                {"idx": 16, "qty": 5},  # Running Shoes
            ],
        },
    ]

    blocks = []
    for data in blocks_data:
        block = Block(
            name=data["name"],
            notes=data["notes"],
            start_day=data["start_day"],
            end_day=data["end_day"],
        )
        session.add(block)
        session.flush()  # Get block ID

        for item_data in data["items"]:  # type: ignore[attr-defined]
            item_dict: dict[str, int] = item_data  # type: ignore[assignment]
            assignment = ItemBlockAssignment(
                item_id=items[item_dict["idx"]].id,
                block_id=block.id,
                quantity=item_dict["qty"],
            )
            session.add(assignment)

        blocks.append(block)

    session.commit()
    return blocks


def seed_customers(session: Session) -> list[Customer]:
    """Create the sample set of 30 customers.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.

    Returns:
        The created Customer rows, in insertion order.
    """
    customers_data = [
        {"first": "Anna", "last": "Meyer", "email": "anna.meyer@example.com"},
        {"first": "Lukas", "last": "Schneider", "email": "lukas.schneider@example.com"},
        {"first": "Sophie", "last": "Bauer", "email": "sophie.bauer@example.com"},
        {"first": "Felix", "last": "Hoffmann", "email": "felix.hoffmann@example.com"},
        {"first": "Emma", "last": "Richter", "email": "emma.richter@example.com"},
        {"first": "Max", "last": "Koch", "email": "max.koch@example.com"},
        {"first": "Laura", "last": "Becker", "email": "laura.becker@example.com"},
        {"first": "Tim", "last": "Schulz", "email": "tim.schulz@example.com"},
        {"first": "Lisa", "last": "Zimmermann", "email": "lisa.zimmermann@example.com"},
        {"first": "Jonas", "last": "Schmitt", "email": "jonas.schmitt@example.com"},
        {"first": "Marie", "last": "Fischer", "email": "marie.fischer@example.com"},
        {"first": "Paul", "last": "Weber", "email": "paul.weber@example.com"},
        {"first": "Lena", "last": "Wagner", "email": "lena.wagner@example.com"},
        {"first": "David", "last": "Becker", "email": "david.becker@example.com"},
        {"first": "Hannah", "last": "Schulze", "email": "hannah.schulze@example.com"},
        {"first": "Leon", "last": "Hoffmann", "email": "leon.hoffmann@example.com"},
        {"first": "Mia", "last": "Schmidt", "email": "mia.schmidt@example.com"},
        {"first": "Ben", "last": "Müller", "email": "ben.mueller@example.com"},
        {"first": "Emilia", "last": "Klein", "email": "emilia.klein@example.com"},
        {"first": "Noah", "last": "Wolf", "email": "noah.wolf@example.com"},
        {"first": "Ella", "last": "Schröder", "email": "ella.schroeder@example.com"},
        {"first": "Luis", "last": "Neumann", "email": "luis.neumann@example.com"},
        {"first": "Amelie", "last": "Braun", "email": "amelie.braun@example.com"},
        {"first": "Henry", "last": "Krüger", "email": "henry.krueger@example.com"},
        {"first": "Clara", "last": "Hartmann", "email": "clara.hartmann@example.com"},
        {"first": "Oscar", "last": "Lange", "email": "oscar.lange@example.com"},
        {"first": "Ida", "last": "Werner", "email": "ida.werner@example.com"},
        {"first": "Anton", "last": "Schmitz", "email": "anton.schmitz@example.com"},
        {"first": "Frieda", "last": "Krause", "email": "frieda.krause@example.com"},
        {"first": "Emil", "last": "Meier", "email": "emil.meier@example.com"},
    ]

    customers = []
    for idx, data in enumerate(customers_data):
        customer = Customer(
            first_name=data["first"],
            last_name=data["last"],
            email=data["email"],
            phone=f"+49 160 {idx:07d}",
        )
        session.add(customer)
        customers.append(customer)

    session.commit()
    return customers


def seed_winning_numbers(
    session: Session, year: int, customers: list[Customer]
) -> list[WinningNumber]:
    """Create 100 winning numbers, realistically distributed across customers.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.
        year: The tombola year the winning numbers belong to.
        customers: The Customer rows created by :func:`seed_customers`.

    Returns:
        The created WinningNumber rows, in insertion order.
    """
    winning_numbers = []
    number = 1

    # Distribute 100 winning numbers across customers
    # Realistic distribution: some customers have more, some have less
    numbers_per_customer = [
        2,
        3,
        3,
        4,
        2,
        5,
        3,
        4,
        2,
        3,  # First 10
        4,
        3,
        2,
        5,
        3,
        4,
        2,
        3,
        4,
        2,  # Next 10
        3,
        4,
        3,
        2,
        5,
        3,
        4,
        2,
        3,
        4,
    ]  # Last 10

    for customer, count in zip(customers, numbers_per_customer, strict=True):
        for _ in range(count):
            winning_number = WinningNumber(
                number=number, customer_id=customer.id, year=year
            )
            session.add(winning_number)
            winning_numbers.append(winning_number)
            number += 1

    session.commit()
    return winning_numbers


def seed_draw(session: Session, year: int, year_metadata: YearMetadata) -> None:
    """Run and persist a draw for the seeded year (AT-177).

    Reuses `DrawQueries`' explicit-session query functions and
    `DrawService`'s shared `execute_and_persist_draw` helper (both taking
    ``session`` explicitly) rather than `DrawQueries.get_items_for_year` /
    `DrawService.run_draw` directly: those resolve the session via
    ``get_current_org_session()`` (a request-scoped ``flask.g`` lookup, see
    ``app/core/shared/db/org_context.py``), which isn't populated yet at
    this point in demo-org creation — there's no "current org" in ``g`` for
    an org that didn't exist when the request started. Also deliberately
    skips `DrawService.run_draw`'s metrics recording, so a synthetic,
    short-lived demo org's draw doesn't pollute real `tombola_draw_runs_total`
    / `_duration_seconds` metrics.

    Args:
        session: An org-scoped SQLAlchemy Session to seed into.
        year: The tombola year to run the draw for.
        year_metadata: The YearMetadata row created by :func:`seed_year`.
    """
    items = items_for_year(session, year)
    blocks = blocks_for_year(session, year)
    execute_and_persist_draw(session, DrawAlgorithm(), year, year_metadata, items, blocks)


def seed_demo_data(session: Session, year: int) -> None:
    """Seed a freshly-provisioned org schema with realistic sample data.

    Runs all of this module's seed steps in the dependency order they
    require (year metadata, then donators, then items which reference
    donators, then blocks which reference items, then customers, then
    winning numbers which reference customers, then a draw over the seeded
    items/blocks) — the single entry point consumed by ``DemoOrgService``
    (AT-152 Task 4) to seed a brand-new demo organization's schema.

    Args:
        session: An org-scoped SQLAlchemy Session (e.g. from
            ``get_org_session``) bound to the schema to seed.
        year: The tombola year to seed data for.
    """
    year_metadata = seed_year(session, year)
    donators = seed_donators(session)
    items = seed_items(session, year, donators)
    seed_blocks(session, items)
    customers = seed_customers(session)
    seed_winning_numbers(session, year, customers)
    seed_draw(session, year, year_metadata)
