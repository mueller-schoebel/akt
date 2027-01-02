#!/usr/bin/env python3
# MAX_LINES_IGNORE - Approved exemption for setup/data scripts
"""Database seeding for AdventskalenderTombola.

Usage:
    flask seed              # Seed with default year (2025)
    flask seed --year 2026  # Seed with custom year
    flask seed --clear      # Clear database only
    flask seed --force      # Skip confirmation prompts
"""

import os
import sys

# Setup backend root path in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import click
from flask.cli import with_appcontext
from sqlalchemy.orm import Session

from app import db
from app.core.shared.db.org_engine import get_org_session
from app.core.shared.db.org_migrations import apply_org_migrations
from app.features.membership.auth.domain.user_model import User
from app.features.membership.customer.domain.models import Customer, WinningNumber
from app.features.membership.donator.domain.models import Donator
from app.features.membership.organization.domain.demo_seed_data import (
    seed_blocks as _seed_blocks,
)
from app.features.membership.organization.domain.demo_seed_data import (
    seed_customers as _seed_customers,
)
from app.features.membership.organization.domain.demo_seed_data import (
    seed_donators as _seed_donators,
)
from app.features.membership.organization.domain.demo_seed_data import (
    seed_items as _seed_items,
)
from app.features.membership.organization.domain.demo_seed_data import (
    seed_winning_numbers as _seed_winning_numbers,
)
from app.features.membership.organization.domain.demo_seed_data import (
    seed_year as _seed_year,
)
from app.features.membership.organization.domain.organization_model import Organization
from app.features.tombola.draw.domain.draw_assignment_model import DrawAssignment
from app.features.tombola.draw.domain.draw_model import DrawResult
from app.features.tombola.item.domain.block_model import Block
from app.features.tombola.item.domain.item_block_assignment_model import (
    ItemBlockAssignment,
)
from app.features.tombola.item.domain.item_model import Item
from app.features.tombola.year.domain.year_metadata_model import YearMetadata


def clear_org_data(session: Session):
    """Clear an organization's tombola data in correct order (respect foreign keys).

    Args:
        session: An org-scoped session (see ``get_org_session``) — the
            org-bound tombola models (``__bind_key__ = "org"``) live in a
            per-org Postgres schema, not the default bind, so they must be
            queried and committed through this session rather than
            ``db.session``/bare ``Model.query`` (HAP-34).
    """
    click.echo(click.style("🗑️  Clearing org data...", fg="yellow"))

    session.query(DrawAssignment).delete()
    session.query(DrawResult).delete()
    session.query(WinningNumber).delete()
    session.query(Customer).delete()
    session.query(ItemBlockAssignment).delete()
    session.query(Block).delete()
    session.query(Item).delete()
    session.query(Donator).delete()
    session.query(YearMetadata).delete()
    session.commit()

    click.echo(click.style("✓ Org data cleared", fg="green"))


def clear_admin_and_organization():
    """Clear the default-bind User and Organization rows."""
    User.query.delete()
    Organization.query.delete()
    db.session.commit()


def seed_admin(organization: Organization):
    """Create the admin user, or reuse it if one already exists for this org.

    Idempotent because the app factory's own ``seed_default_admin`` bootstrap
    (``app/core/shared/utils/app_init_helpers.py``) already creates a
    default-org "admin" user on every non-production app startup — including
    the one implicitly triggered by this very CLI invocation — so a plain
    `flask seed` (no ``--clear``, per HAP-34) always finds that user already
    there and must not error on it.

    The password always comes from the ``ADMIN_PASSWORD`` environment
    variable (see ``.env.example``) — never hardcoded here, so a seeded
    database never ships with a credential that's public in git history
    (AT-62).

    Args:
        organization: The organization to attach the admin user to.
    """
    existing = User.query.filter_by(
        organization_id=organization.id, username="admin"
    ).first()
    if existing:
        click.echo(click.style("✓ Admin user already exists, reusing it", fg="green"))
        return existing

    click.echo(click.style("👤 Creating admin user...", fg="cyan"))

    admin_password = os.getenv("ADMIN_PASSWORD")
    if not admin_password:
        raise click.ClickException(
            "ADMIN_PASSWORD environment variable must be set to seed the admin "
            "user. Copy the default from .env.example into your .env."
        )

    admin = User(
        username="admin",
        email="admin@tombola.example",
        role="admin",
        is_active=True,
        organization_id=organization.id,
    )
    admin.set_password(admin_password)
    db.session.add(admin)
    db.session.commit()

    click.echo(
        click.style(
            f"✓ Admin user created (username: admin, password: {admin_password})",
            fg="green",
        )
    )
    return admin


def seed_year(session: Session, year):
    """Create year metadata.

    Thin CLI wrapper: the actual seeding logic lives in
    ``app.features.membership.organization.domain.demo_seed_data`` (AT-152
    Task 3), shared with the demo-org creation path so both call sites seed
    the exact same sample data from one source of truth. This wrapper only
    adds the dev-CLI console output, unchanged from before the extraction.
    """
    click.echo(click.style(f"📅 Creating Year {year}...", fg="cyan"))

    year_metadata = _seed_year(session, year)

    click.echo(
        click.style(f"✓ Year {year} created (Metadata ID: {year_metadata.id})", fg="green")
    )
    return year_metadata


def seed_donators(session: Session):
    """Create donators.

    Thin CLI wrapper around ``demo_seed_data.seed_donators`` — see
    ``seed_year``'s docstring for why.
    """
    click.echo(click.style("🎁 Creating Donators...", fg="cyan"))

    donators = _seed_donators(session)

    click.echo(click.style(f"✓ {len(donators)} Donators created", fg="green"))
    return donators


def seed_items(session: Session, year, donators) -> list[Item]:
    """Create items (prizes).

    Thin CLI wrapper around ``demo_seed_data.seed_items`` — see
    ``seed_year``'s docstring for why.
    """
    click.echo(click.style("🎁 Creating Items...", fg="cyan"))

    items = _seed_items(session, year, donators)

    total_quantity = sum(item.quantity for item in items)
    click.echo(
        click.style(
            f"✓ {len(items)} Items created ({total_quantity} total prizes)", fg="green"
        )
    )
    return items


def seed_blocks(session: Session, items: list[Item]) -> list[Block]:
    """Create blocks with item assignments.

    Thin CLI wrapper around ``demo_seed_data.seed_blocks`` — see
    ``seed_year``'s docstring for why.
    """
    click.echo(click.style("📦 Creating Blocks...", fg="cyan"))

    blocks = _seed_blocks(session, items)

    click.echo(click.style(f"✓ {len(blocks)} Blocks created", fg="green"))
    return blocks


def seed_customers(session: Session):
    """Create customers.

    Thin CLI wrapper around ``demo_seed_data.seed_customers`` — see
    ``seed_year``'s docstring for why.
    """
    click.echo(click.style("👥 Creating Customers...", fg="cyan"))

    customers = _seed_customers(session)

    click.echo(click.style(f"✓ {len(customers)} Customers created", fg="green"))
    return customers


def seed_winning_numbers(session: Session, year, customers):
    """Create winning numbers distributed across customers.

    Thin CLI wrapper around ``demo_seed_data.seed_winning_numbers`` — see
    ``seed_year``'s docstring for why.
    """
    click.echo(click.style("🎰 Creating Winning Numbers...", fg="cyan"))

    winning_numbers = _seed_winning_numbers(session, year, customers)

    click.echo(
        click.style(
            f"✓ {len(winning_numbers)} Winning Numbers created (1-{len(winning_numbers)})",
            fg="green",
        )
    )
    return winning_numbers


def print_summary(
    year, donators, items, blocks, customers, winning_numbers, admin_password
):
    """Print summary of seeded data."""
    click.echo(click.style("\n" + "=" * 70, fg="cyan"))
    click.echo(click.style("📊 SEED DATA SUMMARY", fg="cyan", bold=True))
    click.echo(click.style("=" * 70, fg="cyan"))
    click.echo(f"Year:              {year}")
    click.echo(f"Admin User:        admin / {admin_password}")
    click.echo(f"Donators:          {len(donators)}")
    click.echo(
        f"Items:             {len(items)} ({sum(i.quantity for i in items)} total prizes)"
    )
    click.echo(
        f"  - With date restrictions: {sum(1 for i in items if i.raffle_start_day > 1 or i.raffle_end_day < 24)}"
    )
    click.echo(f"Blocks:            {len(blocks)}")
    click.echo(f"Customers:         {len(customers)}")
    click.echo(f"Winning Numbers:   {len(winning_numbers)} (1-{len(winning_numbers)})")
    click.echo(click.style("=" * 70, fg="cyan"))

    click.echo(click.style("\n✅ Database seeded successfully!", fg="green", bold=True))
    click.echo(click.style("\n💡 Next steps:", fg="yellow"))
    click.echo(f"   1. Login: admin / {admin_password}")
    click.echo("   2. Start backend: flask run")
    click.echo("   3. Access Swagger UI: http://localhost:5000/apidocs")
    click.echo("   4. Run draw via API or DrawService")


@click.command("seed")
@click.option(
    "--year", default=2025, type=int, help="Year for test data (default: 2025)"
)
@click.option("--force", is_flag=True, help="Skip confirmation prompts")
@click.option("--clear", is_flag=True, help="Only clear database, do not seed")
@with_appcontext
def seed_command(year, force, clear):
    """Seed database with realistic test data for tombola."""
    # Check environment
    env = os.getenv("FLASK_ENV", "development")
    if env == "production" and not force:
        click.echo(
            click.style(
                "⚠️  WARNING: Running in PRODUCTION environment!", fg="red", bold=True
            )
        )
        if not click.confirm(
            "Are you absolutely sure you want to seed production database?"
        ):
            click.echo("Operation cancelled.")
            return

    # Confirm operation
    if not force:
        action = (
            "clear all data"
            if clear
            else f"seed database with test data for year {year}"
        )
        if not click.confirm(
            click.style(f"This will {action}. Continue?", fg="yellow", bold=True)
        ):
            click.echo("Operation cancelled.")
            return

    org = Organization.get_or_create_default()
    apply_org_migrations(org.id)
    session = get_org_session(org.id)

    try:
        if clear:
            # Only ever wipe existing data when --clear is explicitly
            # passed (HAP-34) — a plain `flask seed` must never delete an
            # organization's data out from under it.
            clear_org_data(session)
            clear_admin_and_organization()
            click.echo(
                click.style(
                    "\n✅ Database cleared successfully!", fg="green", bold=True
                )
            )
            return

        # Seed data
        seed_admin(org)
        seed_year(session, year)
        donators = seed_donators(session)
        items: list[Item] = seed_items(session, year, donators)
        blocks = seed_blocks(session, items)
        customers = seed_customers(session)
        winning_numbers = seed_winning_numbers(session, year, customers)

        # Print summary
        print_summary(
            year,
            donators,
            items,
            blocks,
            customers,
            winning_numbers,
            os.getenv("ADMIN_PASSWORD"),
        )

    except Exception as e:
        click.echo(
            click.style(f"\n✗ Error seeding database: {str(e)}", fg="red"), err=True
        )
        session.rollback()
        db.session.rollback()
        import traceback

        traceback.print_exc()
        raise click.ClickException(str(e)) from e
    finally:
        session.close()
