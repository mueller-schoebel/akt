# Documentation Structure Guidelines

## 📁 Documentation Structure

### Docs Folder (`/Docs`)

**Main directory for all project documentation**

```text
/Docs
├── PROJECT_VISION.md          # Project idea and vision
├── README.md                  # Main documentation index
├── Guides/getting-started.md    # Getting started guide
├── ARCHITECTURE.md            # System architecture
├── TESTING_STRATEGY.md        # Test strategy
├── SECURITY.md                # Security concepts
├── TECH_STACK.md              # Technology stack
└── Documentation/             # Organized documentation
    ├── Strategy/              # Documentation strategy
    ├── DevOps/                # DevOps documentation
    └── Specs/                 # Domain specifications
```

### Root-Level Documentation (`/`)

**Only for quick-start and overview**

```text
/
├── README.md                  # Project overview & quick-start
└── .env.example               # Example configuration
```

### Component-Level Documentation

**Technical details in respective directories**

```text
/App/Backend
├── README.md                  # Backend setup & structure
├── requirements.txt           # Python dependencies
└── .env.example              # Backend configuration

/App/Frontend
├── README.md                  # Frontend setup & structure
├── package.json              # NPM dependencies
└── .env.example              # Frontend configuration
```
