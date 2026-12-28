# Documentation Types

## 📝 Documentation Types

### 1. **Strategic Documentation** (Wiki)

**Target Audience**: Developers, architects, project managers

**Content**:

- Project idea and vision
- Architecture decisions
- Design patterns
- Test strategies
- Security concepts
- Coding standards

**Format**:

- Markdown (.md)
- Structured with headings
- Emojis for visual orientation
- Diagrams where appropriate (Mermaid)

**Updates**:

- When architecture changes
- When new features (concept phase)
- Quarterly review

### 2. **Technical Documentation** (Component-Level)

**Target Audience**: Developers (humans & AI)

**Content**:

- Setup instructions
- Project structure
- Technology stack
- Build & deployment
- Troubleshooting

**Format**:

- README.md in respective directory
- Code examples
- Command-line commands

**Updates**:

- When setup changes
- When new dependencies
- When breaking changes

### 3. **API Documentation**

**Target Audience**: Frontend developers, API consumers

**Content**:

- Endpoint descriptions
- Request/response examples
- Authentication
- Error codes

**Format**:

- Swagger/OpenAPI (automatic)
- Wiki/API_GUIDELINES.md (conventions)

**Updates**:

- Automatic via Swagger
- Guidelines when conventions change

### 4. **Code Documentation**

**Target Audience**: Developers

**Content**:

- Docstrings (Python)
- JSDoc (TypeScript)
- Inline comments (only "Why", not "What")

**Format**:

```python
def validate_username(username: str) -> str:
    """
    Validate and sanitize username.

    Rules:
    - 3-50 characters
    - Only alphanumeric, underscore, hyphen, and dot
    - Must start with alphanumeric

    Args:
        username: Username to validate

    Returns:
        Validated username

    Raises:
        ValueError: If username is invalid
    """
```

**Updates**:

- When code changes (always!)
