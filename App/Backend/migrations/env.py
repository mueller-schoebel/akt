import logging
from logging.config import fileConfig

from flask import current_app

from alembic import context

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
#
# `config.config_file_name` is None when this env.py runs against an
# in-memory `Config()` built without an ``alembic.ini`` file (e.g.
# `app.core.shared.db.org_migrations._alembic_config()`, which drives
# Alembic's programmatic API directly) — `fileConfig(None)` raises
# (`configparser` tries to iterate `None` as a list of filenames), so this
# is skipped whenever there's no ini file to read logging config from.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
logger = logging.getLogger('alembic.env')


def get_engine():
    try:
        # this works with Flask-SQLAlchemy>=3 (this project's installed
        # version) without tripping `.get_engine()`'s deprecation warning
        return current_app.extensions['migrate'].db.engine
    except (TypeError, AttributeError):
        # this works with Flask-SQLAlchemy<3 and Alchemical
        return current_app.extensions['migrate'].db.get_engine()


def get_engine_url():
    try:
        return get_engine().url.render_as_string(hide_password=False).replace(
            '%', '%%')
    except AttributeError:
        return str(get_engine().url).replace('%', '%%')


# add your model's MetaData object here
# for 'autogenerate' support
# from myapp import mymodel
# target_metadata = mymodel.Base.metadata
config.set_main_option('sqlalchemy.url', get_engine_url())
target_db = current_app.extensions['migrate'].db

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_metadata():
    bind_key = context.get_x_argument(as_dictionary=True).get("bind")
    if hasattr(target_db, 'metadatas'):
        return target_db.metadatas[bind_key]
    return target_db.metadata


def include_object(object, name, type_, reflected, compare_to):
    """Exclude tables belonging to a different bind than the one being migrated.

    Multiple binds currently share one physical database (schema-per-org
    isolation is a later task) — without this filter, autogenerate reflects
    the whole database and proposes dropping whichever bind's tables aren't
    in the metadata currently being targeted. Scoped specifically to "this
    table belongs to another bind" (not "this table isn't in my bind") so a
    genuine future DROP TABLE — a table actually removed from this bind's
    own models — still autogenerates correctly instead of being silently
    swallowed.
    """
    if type_ == "table" and reflected and compare_to is None:
        bind_key = context.get_x_argument(as_dictionary=True).get("bind")
        other_bind_tables = {
            table_name
            for key, metadata in target_db.metadatas.items()
            if key != bind_key
            for table_name in metadata.tables
        }
        if name in other_bind_tables:
            return False
    return True


def run_migrations_offline():
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url, target_metadata=get_metadata(), literal_binds=True,
        include_object=include_object,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    """Run migrations in 'online' mode.

    In this scenario we need to create an Engine
    and associate a connection with the context.

    Two callers use this function:

    - ``flask db upgrade`` (the CLI): no connection is pre-injected into
      ``config.attributes``, so this falls back to its original behavior —
      open a fresh connection from the default bind's Engine and run on it.
    - ``app.core.shared.db.org_migrations.apply_org_migrations``: injects an
      already-open connection (already routed to a specific organization's
      Postgres schema via ``schema_translate_map``) via
      ``config.attributes["connection"]`` so its ``CREATE SCHEMA`` and the
      migration run share one connection/transaction. When this is present
      it is used as-is instead of opening a second, unrelated connection.

    The org bind's migrations are also tracked in a dedicated
    ``alembic_version_org`` table (rather than the default bind's own
    ``alembic_version``) whenever the target bind (``-x bind=org``, see
    ``get_metadata()``) is ``"org"`` — this keeps its version-tracking
    row(s) scoped to whichever schema this connection is pointed at,
    distinct from the default bind's own history.
    """

    # this callback is used to prevent an auto-migration from being generated
    # when there are no changes to the schema
    # reference: http://alembic.zzzcomputing.com/en/latest/cookbook.html
    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, 'autogenerate', False):
            script = directives[0]
            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info('No changes in schema detected.')

    conf_args = current_app.extensions['migrate'].configure_args
    if conf_args.get("process_revision_directives") is None:
        conf_args["process_revision_directives"] = process_revision_directives

    bind_key = context.get_x_argument(as_dictionary=True).get("bind")
    version_table = "alembic_version_org" if bind_key == "org" else "alembic_version"

    def _configure_and_run(connection):
        context.configure(
            connection=connection,
            target_metadata=get_metadata(),
            include_object=include_object,
            version_table=version_table,
            **conf_args
        )

        with context.begin_transaction():
            context.run_migrations()

    injected_connection = config.attributes.get("connection")
    if injected_connection is not None:
        _configure_and_run(injected_connection)
    else:
        connectable = get_engine()
        with connectable.connect() as connection:
            _configure_and_run(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
