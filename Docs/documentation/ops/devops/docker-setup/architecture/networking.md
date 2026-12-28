# DNS & Service Communication

## 🌐 DNS & Service Communication

Within the Docker network, services can connect using their names:

- Frontend → Backend: `http://backend:5000`
- Frontend Proxy: Vite proxy redirects `/api/*` to `http://backend:5000/api/*`
