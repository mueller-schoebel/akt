# Licensing Strategy

## Overview

The AdventskalenderTombola project is licensed under a **Source-Available** model using the **PolyForm Noncommercial License 1.0.0**. This decision was made to allow community visibility and non-commercial use while reserving commercial rights to the original author.

## License Choice: PolyForm Noncommercial License 1.0.0

- **Why**: It provides a simple, standard legal framework for "free for personal/non-profit use, pay for commercial use".
- **Scope**: Covers both software distribution and "Software as a Service" (SaaS) usage.
- **Commercial Rights**: Commercial use requires a separate agreement with the copyright holder.

## Dependency Audit (April 2026)

A comprehensive audit was performed to ensure compatibility with this restrictive license.

### Findings

- **Permissive Stack**: The majority of dependencies are licensed under **MIT, BSD-3-Clause, or Apache 2.0**.
- **Compatibility**: Permissive licenses allow redistribution under more restrictive terms as long as original copyright notices are preserved.
- **No Copyleft Conflicts**: There are no **GPL, AGPL, or LGPL** dependencies in the production code that would force a specific open-source license (viral effect).

### Key Dependency Licenses

- **Backend (Flask, SQLAlchemy, etc.)**: BSD/MIT - Compatible.
- **Frontend (React, Ant Design, etc.)**: MIT - Compatible.

## Transition from MIT

The project was initially intended to be MIT-licensed but was never formally finalized with a `LICENSE` file. This transition formalizes the legal status before the first major release.

The `license` field in the root `package.json` used to say `MIT`. All manifests now declare the same license as the `LICENSE` file: `PolyForm-Noncommercial-1.0.0` (root and workspace `package.json` files, `package-lock.json` metadata, `App/Backend/pyproject.toml`). The `LICENSE` file is authoritative if a manifest ever disagrees.

## Contributor Guidelines

To maintain commercial autonomy, all significant contributions must be made under a **Contributor License Agreement (CLA)**.

## Commercial Inquiries

For commercial licensing, please contact: `[Insert Contact Email]`
