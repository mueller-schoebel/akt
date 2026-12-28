# Migration Troubleshooting

## Common Issues

### "No changes in schema detected"

**Symptoms**: Migration command reports no changes found
**Causes**:

- Database has tables from old `db.create_all()` method
- Model changes not saved or not imported
- Alembic cache issues

**Solutions**:

```bash
# Delete database and recreate (development only)
rm app.db
flask db upgrade

# Or create empty migration and edit manually
flask db revision -m "Manual changes"
# Then edit the generated file
```

### Migration conflicts

**Symptoms**: Multiple developers create conflicting migrations
**Solutions**:

- Coordinate migration creation in team
- Merge migration branches carefully
- Use `flask db merge` for conflicting heads

### Alembic can't detect changes

**Symptoms**: Certain changes not detected automatically
**Causes**:

- Data-only migrations
- Complex schema changes
- Database-specific features

**Solutions**:

```bash
# Create empty migration
flask db revision -m "Manual migration"

# Edit the generated file with custom SQL
# Example in migrations/versions/xxx_manual.py:
def upgrade():
    op.execute("ALTER TABLE user ADD COLUMN profile_pic VARCHAR(255)")

def downgrade():
    op.drop_column('user', 'profile_pic')
```

### Migration fails during upgrade

**Symptoms**: `flask db upgrade` fails with errors
**Common causes**:

- SQL syntax errors
- Constraint violations
- Permission issues

**Recovery**:

```bash
# Check current status
flask db current

# View migration history
flask db history

# Rollback if possible
flask db downgrade

# Fix migration and retry
```

### Database connection issues

**Symptoms**: Migration commands fail with connection errors
**Checks**:

- Database server running
- Connection string correct
- User has proper permissions
- Network connectivity

### Large migration performance

**Symptoms**: Migration takes too long or blocks database
**Solutions**:

- Break large migrations into smaller ones
- Schedule during maintenance windows
- Use database-specific optimization
- Consider online schema changes for production

## Debugging Commands

```bash
# Show current revision
flask db current

# Show migration history
flask db history

# Show pending migrations
flask db heads

# Check migration status
flask db show <revision>
```

## Emergency Recovery

### Complete Rollback

```bash
# Get current revision
flask db current

# Rollback to specific revision
flask db downgrade <safe_revision>

# Restore from backup if needed
psql database < backup.sql
```

### Force Migration State

```bash
# Mark migration as applied (dangerous!)
flask db stamp <revision>

# Only use when migration was applied manually
```

## Prevention

### Development Practices

- Always test migrations on fresh database
- Review generated migration SQL
- Use version control for migrations
- Document complex migrations

### Production Practices

- Always backup before migration
- Test on staging first
- Have rollback plan ready
- Monitor during deployment
