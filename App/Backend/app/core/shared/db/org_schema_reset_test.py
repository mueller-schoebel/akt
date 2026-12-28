"""Guard for the template reset behind the ``test_organization`` fixture.

Every test must start with an empty organization schema whose identity
sequences begin at 1, whatever earlier tests in the same worker changed.
Sequences do not roll back, so a rolled-back insert leaves an empty table whose
next id is no longer 1. The two tests below cover that case: the first leaves
exactly that state behind, and the second asserts it has been reset. Each test
asserts only things that hold whatever ran before it, so the pair passes in
either order.
"""

from sqlalchemy import text

from app.core.shared.db.org_engine import get_org_session
from app.features.tombola.item.domain.block_model import Block


def test_rolled_back_insert_leaves_no_row(test_organization):
    """A flushed-then-rolled-back insert leaves no row behind.

    Args:
        test_organization: Organization whose schema is reset between tests.
    """
    session = get_org_session(test_organization["id"])
    try:
        assert session.execute(text("SELECT count(*) FROM blocks")).scalar() == 0

        session.add(Block(name="Rolled back block", start_day=1, end_day=24))
        session.flush()
        session.rollback()

        assert session.execute(text("SELECT count(*) FROM blocks")).scalar() == 0
    finally:
        session.close()


def test_first_block_gets_id_one_after_reset(test_organization):
    """The first block of every test is id 1 and the table starts empty.

    Args:
        test_organization: Organization whose schema is reset between tests.
    """
    session = get_org_session(test_organization["id"])
    try:
        assert session.execute(text("SELECT count(*) FROM blocks")).scalar() == 0

        session.add(Block(name="Guard block", start_day=1, end_day=24))
        session.commit()

        assert session.execute(text("SELECT id FROM blocks")).scalar() == 1
    finally:
        session.close()
