# Database Setup & Management

This project uses **PostgreSQL** as its primary database system for both local development and production environments. **SQLite** is used exclusively for running fast, isolated backend unit tests.

---

## Development Database (PostgreSQL via Docker)

To run the application locally, you start the PostgreSQL database inside a Docker container.

### 1. Start the Database Container

From the root directory or the `App/` directory, start only the database service:

```bash
cd App
docker compose up -d db
```

This starts the `advent-db` container in the background, which maps the PostgreSQL port `5432:5432` to your host machine.

### 2. Configure Environment Variables

Copy `App/Backend/.env.example` to `App/Backend/.env`. Set the database URL to match your `POSTGRES_PASSWORD`:

```env
DATABASE_URL=postgresql://tombola:<db-password>@localhost:5432/tombola
```

### 3. Initialize/Upgrade Database Schema

Once the container is running and healthy (wait ~5 seconds), apply the migration files to create the tables:

```bash
cd App/Backend
venv/bin/flask db upgrade
```

---

## Migrating Data from SQLite to PostgreSQL

If you have existing data in a local SQLite file (`instance/adventskalender.db`), you can migrate it to PostgreSQL using the provided topological migration script.

1. **Verify your local PostgreSQL is running and migrated** (see steps above).
2. **Execute the migration script**:

   ```bash
   cd App/Backend
   PYTHONPATH=. SQLITE_DATABASE_URL=sqlite:///instance/adventskalender.db venv/bin/python scripts/migrate_sqlite_to_postgres.py
   ```

The script will automatically copy all tables in correct foreign-key dependency order and reset the primary key sequences (`setval`) in PostgreSQL.

---

## Production Database (PostgreSQL)

In production, database credentials should be provided securely via environment variables (e.g. injected from GitHub Secrets).

### Required Environment Variables

- `DATABASE_URL`: Connection string (e.g. `postgresql://user:pass@prod-db-host:5432/db_name`).
- `FLASK_ENV`: Must be set to `production`.

---

## Database Migrations

Database schema changes are managed with Flask-Migrate (Alembic).

### Creating a Migration

When you modify models in the `app/` folder, generate a new migration file:

```bash
cd App/Backend
venv/bin/flask db migrate -m "Add new_column to users table"
```

This generates a version file in `App/Backend/migrations/versions/`.

### Applying Migrations

```bash
# Upgrade database to the latest schema
venv/bin/flask db upgrade
```

---

## Database Inspection

### Connecting via GUI Client (DBeaver, TablePlus, pgAdmin)

Use the local credentials defined in your `.env` file:

- **Host**: `localhost`
- **Port**: `5432`
- **User**: `tombola`
- **Password**: value of `POSTGRES_PASSWORD`
- **Database**: `tombola`

### Connecting via CLI (Inside Container)

You can directly log into the database shell inside the running container:

```bash
docker exec -it advent-db psql -U tombola -d tombola
```

Standard SQL commands:

- `\dt` - List all tables
- `\d <table_name>` - Show table schema
- `\q` - Quit the shell
