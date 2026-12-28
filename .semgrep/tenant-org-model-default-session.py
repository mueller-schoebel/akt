# Test cases for tenant-org-model-default-session (run: cd .semgrep && semgrep --test .).
from sqlalchemy import select

from app import db
from app.core.shared.db.org_context import get_current_org_session


def default_session_reads(item_id, year):
    # ruleid: tenant-org-model-default-session
    a = Item.query.filter_by(year=year).all()
    # ruleid: tenant-org-model-default-session
    b = db.session.query(Customer).all()
    # ruleid: tenant-org-model-default-session
    c = db.session.query(WinningNumber.number).filter(WinningNumber.year == year).all()
    # ruleid: tenant-org-model-default-session
    d = db.session.get(Donator, item_id)
    # ruleid: tenant-org-model-default-session
    e = db.session.execute(select(DrawResult).where(DrawResult.year == year))
    # ruleid: tenant-org-model-default-session
    f = db.session.scalars(select(Block)).all()
    return a, b, c, d, e, f


def default_session_writes(name):
    # ruleid: tenant-org-model-default-session
    db.session.add(DeliveryMethod(name=name, year=2026))
    item = Item(name=name)
    # ruleid: tenant-org-model-default-session
    db.session.add(item)
    db.session.commit()


def org_session_is_fine(item_id, year):
    session = get_current_org_session()
    # ok: tenant-org-model-default-session
    items = session.query(Item).filter_by(year=year).all()
    item = Item(name="x")
    # ok: tenant-org-model-default-session
    session.add(item)
    # ok: tenant-org-model-default-session
    session.get(Customer, item_id)
    return items


def public_schema_models_are_fine(slug):
    # ok: tenant-org-model-default-session
    org = Organization.query.filter_by(slug=slug).first()
    user = User(username="u")
    # ok: tenant-org-model-default-session
    db.session.add(user)
    # ok: tenant-org-model-default-session
    db.session.query(SuperAdmin).all()
    return org
