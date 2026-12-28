# AI-Optimized Documentation

## 🤖 AI-Optimized Documentation

### Principles for AI Assistants

#### 1. **Context Before Code**

AIs should **first** read the relevant documentation:

```text
Workflow for AI:
1. Read /Docs/PROJECT_VISION.md
2. Read /Docs/ARCHITECTURE.md
3. Read /Docs/TESTING_STRATEGY.md
4. Then: Write/modify code
```

#### 2. **Structured Information**

- Clear headings
- Numbered lists
- Checkboxes for status
- Code blocks with syntax highlighting

#### 3. **Explicit Instructions**

**GOOD**:

```markdown
## Implement Authentication

1. Use JWT (Flask-JWT-Extended)
2. Token lifetime: 1h (Access), 30d (Refresh)
3. Implement blacklist for logout
4. Protect all routes except /health and /login
```

**BAD**:

```markdown
Implement auth somehow
```

#### 4. **File References**

Always specify complete paths:

```markdown
The configuration is located in:
`/App/Backend/app/config/config.py`

Not: "in config.py" or "in the config"
```

#### 5. **Code Examples**

Always with complete context:

```python
# In: /App/Backend/app/routes/auth_routes.py
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

@bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    # Implementation
    pass
```

### AI Prompts for Documentation

#### When creating new features

```text
Context:
- Read /Docs/ARCHITECTURE.md
- Read /Docs/TESTING_STRATEGY.md
- Feature: [Description]

Task:
1. Implement feature
2. Write tests
3. Update /Docs/ARCHITECTURE.md if necessary
4. Update relevant README.md
```

#### When fixing bugs

```text
Context:
- Bug description: [Details]
- Affected file: [Path]

Task:
1. Analyze bug
2. Fix code
3. Add test (regression prevention)
4. Document fix in code comment
```
