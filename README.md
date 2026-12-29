# 🎄 AdventskalenderTombola

**Advent Calendar Raffle Management Software**

Complete end-to-end management software for advent calendar raffle events. Manage prizes and donors, track winning numbers and customers, intelligently distribute prizes across 24 days with domain constraints (date ranges, bundled items, winner limits), and generate tax-compliant documentation and reports.

## 🎯 For Event Organizers

**Tired of managing raffles in spreadsheets?**

AdventskalenderTombola handles the complexity:

- 📦 **Prize Management** — Register donated prizes with donor info, values, availability dates
- 🎫 **Customer Tracking** — Manage buyer information and winning numbers (1-N per customer)
- 🎲 **Intelligent Draw Algorithm** — Automatically distributes prizes fairly while respecting:
  - **Date constraints** — Some prizes only available on certain days
  - **Bundled items** — Grouped prizes (e.g., massage + skincare) drawn together
  - **Winner limits** — Prevent customers from winning too many prizes
- 📊 **Exports & Reports** — Tax documentation, donor thank-you lists, winner notifications

**Currently available:** Prize management, customer tracking, draw algorithm  
**Coming soon:** Advanced reporting, email notifications, public winner announcements

## 👨‍💻 For Developers

This is a **production-quality full-stack application** showcasing modern architecture principles:

**Unique technical aspects:**

- **Constraint solver** — Draw algorithm respects complex domain rules
- **Year-based multi-tenancy** — Support multiple raffle events scoped to years
- **Modular architecture** — Clean separation: API routes → services → models → database
- **Type-safe frontend** — React + TypeScript with strict type checking
- **Domain-driven design** — Core business logic (DrawService, DrawAlgorithm) isolated from infrastructure

**Good starter for learning:**

- Full-stack development (React + Flask)
- Constraint-based algorithm design
- Practical authentication patterns (JWT + refresh tokens)
- Test-driven development (unit + integration tests)
- Multi-tier architecture patterns

## 🚀 Getting Started

### For End-Users (Event Organizers)

```bash
# Deploy using Docker (coming soon)
docker-compose up
# Then access http://localhost:5000
```

See [Deployment Guide](./Docs/guides/setup/environment/deployment.md) for production setup.

### For Developers

```bash
git clone https://github.com/mueller-schoebel/akt.git
cd akt

# Backend (Python 3.13+, matching CI and the Docker image)
cd App/Backend && python -m venv venv
.\venv\Scripts\Activate.ps1  # or: source venv/bin/activate
pip install -r requirements.txt && flask db upgrade && flask seed --force
flask run  # http://localhost:5000

# Frontend (Node 22, see .nvmrc; new terminal)
cd App/Frontend && npm install && npm run dev  # http://localhost:5173
```

> **Donator logo uploads need a healthy ClamAV.** `docker compose up -d` starts the `clamav` service; the app boots even if it is down or still loading signatures (first start downloads them and needs internet + ~1–2 GB RAM) — the logo upload is then disabled, and a Super Admin can see the cause and start/restart the container in the Super Admin screen. The Docker path needs Docker Compose >= 2.20 and, for the Super Admin container control, `DOCKER_GID` (host docker group id, `getent group docker`) in `App/.env`. Running the backend directly on the host (`flask run` / `make dev-backend`) needs `docker compose up -d clamav` (from `App/`); container control from the UI is unavailable there (no `DOCKER_PROXY_URL`). Uploads never skip the virus scan.

**Setup Guide:** [Docs/guides/setup/](./Docs/guides/setup/)

**Windows:** the root and `App/Backend` `Makefile`s (`make dev`, `make lint`, `make clean-ports`, etc.) work cross-platform, but `make` itself isn't available in plain `cmd`/PowerShell — run them from [Git Bash](https://git-scm.com/downloads/win) (bundled with Git for Windows) or WSL.

## 📚 Documentation

- **[Docs/guides/](./Docs/guides/)** — Setup guides, tutorials, best practices
- **[Docs/documentation/](./Docs/documentation/)** — Architecture, specifications, strategy, DevOps
- **[Docs/common-pitfalls/](./Docs/documentation/common-pitfalls/)** — Common issues & troubleshooting
- **[Docs/dods/](./Docs/dods/)** — Definition of Done checklists for features
- **[.github/agents/](./.github/agents/)** — AI agent customizations & prompting guide

### Quick Links

**Frontend Development**

- [Frontend Architecture](./Docs/documentation/architecture/frontend/architecture.md) — Screen organization, context patterns, path aliases
- [Context Provider/Hook Mismatch](./Docs/documentation/common-pitfalls/frontend-api/context-provider-mismatch.md) — Debugging "useAuth must be used within AuthProvider" errors
- [Testing Context Providers](./Docs/guides/testing/component-testing/context-provider-testing.md) — Provider wrapping, testing patterns

**Testing**

- [Testing Best Practices](./Docs/guides/testing/fundamentals/testing-best-practices.md) — Unit, integration, and E2E strategies

## 🛠️ Technology Stack

**Frontend:** React 19 + TypeScript + Vite + Ant Design 5  
**Backend:** Flask 3 + SQLAlchemy 2 + JWT + Bcrypt  
**Database:** SQLite (dev) / PostgreSQL (prod)  
**Testing:** Vitest (frontend) + Pytest (backend)

## 📁 Project Structure

```text
├── Docs/                 # 📚 Full documentation
│   ├── guides/          # Practical how-to guides
│   ├── documentation/   # Architecture, specs, strategy
│   └── dods/            # Definition of Done checklists
├── App/
│   ├── Frontend/        # React + TypeScript
│   └── Backend/         # Flask + Python
└── .github/agents/      # AI agent customizations
```

## 🧪 Testing

```bash
pytest                    # Backend tests
npm test                  # Frontend tests (watch)
```

See [Docs/guides/testing/](./Docs/guides/testing/) for details.

## 🤝 Contributing, Issues & Security

- **Contributing:** see [CONTRIBUTING.md](./CONTRIBUTING.md). Code contributions are by invitation until a contributor license agreement (CLA) is in place. Bug reports and ideas are welcome at any time. Quality standards: [Frontend](./Docs/documentation/ops/security/security-practices/code-quality/frontend-quality.md), [Backend](./Docs/documentation/ops/security/security-practices/code-quality/backend-quality.md), [Definition of Done](./Docs/dods/).
- **Issues:** open them in this repository with the [bug or story template](https://github.com/mueller-schoebel/akt/issues/new/choose). Conventions: [issue tracking](./Docs/documentation/strategy/process/workflows/issue-tracking.md).
- **Security:** never report vulnerabilities in public issues. Follow [SECURITY.md](./SECURITY.md) (GitHub Private Vulnerability Reporting).
- **Workflow:** all changes go through pull requests into `dev`; `main` receives releases only.

**For AI-assisted development:**

- See [Prompting Guide](./.github/agents/prompting-guide.md)
- Use [Agent Customizations](./.github/agents/) for domain knowledge

## 📄 License

This project is licensed under the **PolyForm Noncommercial License 1.0.0** (SPDX: `PolyForm-Noncommercial-1.0.0`).

Copyright 2026 Müller & Schoebel Digital Partner GbR.

- **Non-Commercial use**: Free for personal, educational, and non-profit use.
- **Commercial use**: Requires a separate agreement with the copyright holder.

The [LICENSE](LICENSE) file is authoritative. The `license` fields in `package.json` (root, `App/Frontend`, `App/CustomerPWA`) and in `App/Backend/pyproject.toml` declare the same license. Please see the [LICENSE](LICENSE) and [NOTICE](Docs/licensing/NOTICE.md) files for full legal details and third-party attribution. For commercial licensing inquiries, please contact the maintainer.

For a detailed explanation of our licensing strategy and dependency audit, see [Licensing Strategy](Docs/documentation/strategy/licensing.md).
