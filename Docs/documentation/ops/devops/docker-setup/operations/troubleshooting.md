# Troubleshooting

## ❓ Troubleshooting

### Service Won't Start

```bash
docker compose logs backend   # or frontend
docker compose ps
```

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
