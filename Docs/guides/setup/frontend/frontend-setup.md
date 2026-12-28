# Frontend Setup & Running

Install JavaScript dependencies and start the React development server.

## Install Dependencies

```bash
cd App/Frontend

# Install npm packages
npm install
```

This reads `package-lock.json` and installs exact versions of all dependencies.

## Start Development Server

```bash
npm run dev
```

**Frontend runs at:** [http://localhost:5173](http://localhost:5173)

### Verify Frontend is Running

Open [http://localhost:5173](http://localhost:5173) in your browser. You should see the application.

## Available Scripts

```bash
npm run dev          # Start dev server with hot-reload
npm run build        # Production build
npm run preview      # Preview production build locally
npm run test         # Run tests in watch mode
npm run test:run     # Run tests once
npm run test:coverage # Run tests with coverage report
npm run lint         # Run ESLint
```

## Development Workflow

### Code Changes

```bash
# Edit files in App/Frontend/src/

# Changes auto-reload in browser
# (hot module replacement)
```

### File Structure

```text
App/Frontend/
├── src/
│   ├── components/   # React components
│   ├── pages/       # Page components
│   ├── services/    # API services
│   ├── utils/       # Utility functions
│   ├── styles/      # Global styles
│   └── App.tsx      # Root component
├── public/          # Static assets
├── index.html       # Entry HTML
└── vite.config.ts   # Vite configuration
```

### Environment Variables

See [Prerequisites & Setup](../environment/prerequisites-setup.md) for `.env` configuration.

Change `VITE_API_BASE_URL` to point to your backend:

```env
# Development (local backend)
VITE_API_BASE_URL=http://localhost:5000

# Production (deployed backend)
VITE_API_BASE_URL=https://api.example.com
```

## Build for Production

```bash
# Create optimized production build
npm run build

# Output goes to dist/
```

The `dist/` folder contains all static files ready for deployment.

### Preview Production Build

```bash
npm run preview

# Opens http://localhost:4173
```

This lets you test the production build locally.

## Browser DevTools

Recommended browser extensions for development:

- **React DevTools**: For React component inspection
- **Redux DevTools**: For state management debugging (if used)

## Related Documentation

- [Backend Setup](../backend/backend-setup.md)
- [Testing](../testing/testing.md)
- [Frontend Troubleshooting](frontend-troubleshooting.md)
- [Common Setup Issues](../common-setup-issues.md)
