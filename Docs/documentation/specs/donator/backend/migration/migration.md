# Migration

## 🔄 Migration

### Database Migration Strategy

The donator management system uses Flask-Migrate (Alembic) for database schema versioning and migration management.

### Migration Files Structure

```text
migrations/
├── versions/
│   ├── 001_initial_migration.py
│   ├── 002_add_donator_table.py
│   ├── 003_add_donator_indexes.py
│   └── ...
├── alembic.ini
└── env.py
```

### Creating Migrations

#### Automatic Migration Generation

```bash
# Generate migration from model changes
flask db migrate -m "Add donator table"
```

#### Manual Migration Creation

```bash
# Create empty migration for manual changes
flask db revision -m "Custom donator changes"
```

### Migration Commands

#### Development Workflow

```bash
# Initialize migrations (first time only)
flask db init

# Create migration after model changes
flask db migrate -m "Add donator table"

# Apply migration to database
flask db upgrade

# Rollback migration
flask db downgrade
```

#### Production Deployment

```bash
# Apply all pending migrations
flask db upgrade

# Check migration status
flask db current

# Show migration history
flask db history
```

### Donator Table Migration

#### Initial Migration (002_add_donator_table.py)

```python
def upgrade():
    op.create_table('donators',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('street', sa.String(length=100), nullable=True),
        sa.Column('house_number', sa.String(length=20), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('postal_code', sa.String(length=5), nullable=True),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('email', sa.String(length=120), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email')
    )

def downgrade():
    op.drop_table('donators')
```

#### Index Migration (003_add_donator_indexes.py)

```python
def upgrade():
    op.create_index('ix_donators_name', 'donators', ['name'])
    op.create_index('ix_donators_email', 'donators', ['email'])
    op.create_index('ix_donators_created_at', 'donators', ['created_at'])

def downgrade():
    op.drop_index('ix_donators_name', 'donators')
    op.drop_index('ix_donators_email', 'donators')
    op.drop_index('ix_donators_created_at', 'donators')
```

### Migration Best Practices

#### Migration Naming

- Use descriptive names: `add_donator_table`, `add_donator_indexes`
- Include ticket numbers: `add_donator_table_JIRA-123`
- Use timestamps for ordering: `20240115_add_donator_table`

#### Migration Content

- Keep migrations atomic and reversible
- Test both upgrade and downgrade paths
- Include data migrations when necessary
- Document complex migrations

#### Migration Testing

- Test migrations on development database
- Backup production data before migration
- Have rollback plan for failed migrations
- Monitor performance impact of migrations

### Migration Rollback & Troubleshooting

**Safe Rollback:**

```bash
flask db downgrade <revision_id>    # To specific revision
flask db downgrade -1               # One step back
```

**Common Issues & Recovery:**

- **Migration not detected:** Ensure model changes are saved; run `flask db migrate -m "..."`
- **Migration conflicts:** Resolve merge conflicts in migration files
- **Data loss:** Always backup before running migrations
- **Performance issues:** Large migrations may need special handling

**Recovery Steps:**

1. Backup current database state
2. Identify problematic migration
3. Create fix migration or rollback
4. Test on development environment
5. Apply fix to production
