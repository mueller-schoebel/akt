# Test cases for tenant-year-unscoped-read (run: cd .semgrep && semgrep --test .).
from sqlalchemy import func, select


def bad(session):
    # ruleid: tenant-year-unscoped-read
    items = session.query(Item).all()
    # ruleid: tenant-year-unscoped-read
    numbers = session.query(WinningNumber).order_by(WinningNumber.number).all()
    # ruleid: tenant-year-unscoped-read
    methods = session.scalars(select(DeliveryMethod)).all()
    # ruleid: tenant-year-unscoped-read
    session.query(DrawResult).delete()
    return items, numbers, methods


def ok(session, year, customer_id, item_id):
    # ok: tenant-year-unscoped-read
    a = session.query(Item).filter_by(year=year).all()
    # ok: tenant-year-unscoped-read
    b = session.query(WinningNumber).filter(WinningNumber.customer_id == customer_id).all()
    # ok: tenant-year-unscoped-read
    c = session.scalars(select(DeliveryMethod).where(DeliveryMethod.year == year)).all()
    # ok: tenant-year-unscoped-read
    d = session.get(Item, item_id)
    # ok: tenant-year-unscoped-read
    e = session.query(func.max(Item.year)).scalar()
    # ok: tenant-year-unscoped-read
    f = session.query(Customer).all()
    return a, b, c, d, e, f
