# Production Migration Deployment

## Deployment Process

### Before Deploying Code

1. **On development machine**:

   ```bash
   # Create migration for your changes
   flask db migrate -m "Description of changes"

   # Commit migrations to version control
   git add migrations/versions/*.py
   git commit -m "Add migration for feature X"
   git push
   ```

2. **On production server**:

   ```bash
   # Pull latest code
   git pull

   # Backup database (recommended)
   pg_dump your_database > backup_$(date +%Y%m%d_%H%M%S).sql

   # Apply migrations
   flask db upgrade

   # Verify migration success
   flask db current

   # Restart application
   systemctl restart your-app
   ```

## Safety Measures

### Database Backup

The production database is also backed up automatically on a daily schedule — see
Automated Database Backup. That doesn't replace this step: always take
an extra manual backup immediately before a migration, since the automated backup may
be hours old.

```bash
# PostgreSQL backup
pg_dump -U username -h hostname database_name > backup.sql

# Restore if needed
psql -U username -h hostname database_name < backup.sql
```

### Staging Environment

Test migrations on staging before production:

1. Deploy to staging
2. Run migrations
3. Test application functionality
4. Verify data integrity
5. Only then deploy to production

### Rollback Plan

Have a rollback plan ready:

- Know which migration revision to rollback to
- Test rollback procedure
- Have backup ready for restore

## Monitoring

### Post-Deployment Checks

- Verify application starts successfully
- Check database connections
- Monitor error logs
- Validate critical functionality
- Confirm data integrity

### Migration Logging

Migrations are logged automatically. Check logs for:

- Migration application success
- Any errors during migration
- Performance impact during migration
