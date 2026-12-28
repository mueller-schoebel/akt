# Migration Best Practices

## Development Guidelines

### Migration Creation

- **Always review generated migrations** - Alembic may not detect all changes correctly
- **Keep migrations small** - One logical change per migration
- **Use descriptive names** - Make migration purpose clear from the name
- **Test migrations** - Apply and rollback on development database

### Code Changes

- **Never edit applied migrations** - Create new migrations for changes
- **Coordinate with team** - Avoid migration conflicts in team environments
- **Document complex migrations** - Add comments for non-obvious changes

## Production Safety

### Pre-Deployment

- **Backup database** - Always backup before migrations
- **Test on staging** - Verify migrations work in staging environment
- **Have rollback plan** - Know how to revert if needed
- **Schedule during maintenance** - Apply during low-traffic periods

### Deployment Process

- **Apply migrations before code** - Ensure schema is ready for new code
- **Monitor during deployment** - Watch for errors and performance issues
- **Verify after deployment** - Confirm application works with new schema

## Maintenance

### Regular Tasks

- **Clean up old migrations** - Remove unnecessary historical migrations
- **Monitor migration performance** - Large migrations may need optimization
- **Update dependencies** - Keep Flask-Migrate and SQLAlchemy updated

### Database Health

- **Regular backups** - Automated backup procedures
- **Index optimization** - Monitor and optimize database indexes
- **Storage monitoring** - Watch database growth and plan accordingly

## Common Patterns

### Safe Migration Types

- Adding nullable columns
- Adding new tables
- Adding indexes
- Renaming columns (with care)

### Risky Migration Types

- Dropping columns/tables (data loss)
- Changing column types (data conversion)
- Complex data migrations (custom SQL needed)

### When to Use Raw SQL

- Data transformations during migration
- Complex schema changes
- Performance-critical operations
- Database-specific features
