# Troubleshooting

## ❓ Troubleshooting

### Service Won't Start

```bash
docker compose logs backend   # or frontend
docker compose ps
```

### Database Error in the Backend Log

A database error is logged by type and identifiers, followed by the stack, for example:

```text
sqlalchemy.exc.IntegrityError sqlstate=23505 constraint=uq_user_org_email table=user
```

- `sqlstate`: look it up in the [PostgreSQL error codes](https://www.postgresql.org/docs/16/errcodes-appendix.html)
- `constraint`, `table`, `column`: the affected schema objects, if Postgres names them
- `reason`: the cause of a connection, resource or server problem, or the name of a missing table or column
- `error_code`: the code of the domain exception that wraps the database error, the same as in the API response
- `sqlalchemy_code`: shown when there is no SQLSTATE; explained at `https://sqlalche.me/e/21/<code>`
- ` <- `: separates linked errors in a message; the error on the right led to the one on the left
- `request_id`: only with `LOG_FORMAT=json`; the same value in all log lines of the request and in the
  `X-Request-ID` response header

The format comes from `App/Backend/app/core/shared/utils/db_error_log.py`.

### Port Already in Use

```bash
# Change in docker-compose.yml:
ports:
  - "8000:5000"    # Host:Container
  - "8080:5173"
```

### Network Doesn't Exist

```bash
docker network create proxy-tier
docker compose up -d
```

### Permission Denied on Volume

```bash
sudo chown -R $USER:$USER ./App
```
