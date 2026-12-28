# Getting Started

This guide helps you get the AdventskalenderTombola application running quickly after completing the initial setup.

## 🚀 Quick Start

### Backend (Terminal 1)

```bash
cd App/Backend
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac
pip install -r requirements-dev.txt
copy .env.example .env  # Windows
cp .env.example .env    # Linux/Mac
python app.py
```

### Frontend (Terminal 2)

```bash
cd App/Frontend
npm install
copy .env.example .env  # Windows
cp .env.example .env    # Linux/Mac
npm run dev
```

## 🔐 Default Login

After first start, use these credentials:

- **Username**: `admin`
- **Password**: value of `ADMIN_PASSWORD` in `App/Backend/.env`

## 🌐 Access URLs

- **Frontend**: <http://localhost:5173>
- **Backend API**: <http://localhost:5000>
- **API Documentation**: <http://localhost:5000/apidocs> (development only)

## ✅ Verify Installation

1. Frontend loads without errors
2. Login works with admin credentials
3. API documentation accessible
4. No console errors in browser/terminal

## ⚠️ Production Setup

Before deploying to production:

1. Change default admin password
2. Update secret keys in `.env` files
3. Set `FLASK_ENV=production`
4. Configure HTTPS
5. Update CORS origins

## 📚 Next Steps

- Detailed installation instructions
- Authentication endpoints
- Complete documentation overview
