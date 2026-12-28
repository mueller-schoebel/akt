# Project Setup Guide

This document contains general, non-domain-specific setup for AdventskalenderTombola.

## Backend

1. Go to backend folder:

   ```bash
   cd App/Backend
   ```

2. Create and activate virtual env:

   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # venv\Scripts\activate # Windows
   ```

3. Install requirements (dev lock: runtime packages plus pytest and the linters; `requirements.txt` alone is what the Docker image installs):

   ```bash
   pip install --require-hashes -r requirements-dev.txt
   ```

4. Copy environment template:

   ```bash
   cp .env.example .env
   ```

5. Start backend:

   ```bash
   python app.py
   ```

## Frontend

1. Go to frontend folder:

   ```bash
   cd App/Frontend
   ```

2. Install dependencies:

   ```bash
   npm install
   ```

3. Copy environment template:

   ```bash
   cp .env.example .env
   ```

4. Start dev server:

   ```bash
   npm run dev
   ```
