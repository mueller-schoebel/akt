# Production Considerations

## 🔐 Production Considerations

- [ ] Set secrets (JWT_SECRET_KEY, SECRET_KEY) in GitHub Actions or .env
- [ ] Set `FLASK_ENV=production` for backend
- [ ] Configure CORS origins to your domain(s)
- [ ] Switch database to PostgreSQL in production
- [ ] Set up SSL/TLS via reverse proxy (Traefik, Nginx)
- [ ] Configure logging & monitoring
