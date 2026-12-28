---
name: recap-and-extract-learnings
description: Structured workflow for recapping a completed task, extracting technical/process/domain learnings, and turning them into documentation or role/skill updates. Use after finishing a task to capture reusable knowledge.
---

# Recap Chat & Extract Learnings

Use when:

- Task completed and need to review the conversation
- Want to identify learnings, patterns, and insights
- Determine if documentation needs updates
- Decide what to add, modify, or clarify in the agents folder
- Build institutional knowledge from completed work

Purpose:
This is a **continuous improvement workflow**. After completing a task using agents prompts, this skill helps you:

1. Recap what happened
2. Extract key learnings and patterns
3. Identify documentation gaps
4. Update agents folder (roles/skills) based on real-world experience

Process:

### 1. **Recap the Conversation**

- Summarize what problem was solved
- What approach was taken?
- What tools/techniques were used?
- What were the key decisions made?
- How did the solution evolve during the task?

### 2. **Extract Learnings**

**Technical Insights:**

- What patterns or techniques emerged?
- What best practices were applied or discovered?
- What pitfalls were encountered?
- What anti-patterns should be avoided?

**Process Insights:**

- Did the agents prompts help or hinder?
- What guidance was missing?
- What would have made the task easier?
- What assumptions proved wrong?

**Domain Insights:**

- What about the codebase did you learn?
- New constraints or trade-offs discovered?
- Clarifications about project conventions?

### 3. **Identify Documentation Gaps**

Ask yourself:

- Is there a guide that SHOULD exist but doesn't?
- Did you search for docs that didn't exist?
- Would future developers benefit from what you learned?
- Are there setup/gotchas/best practices not documented?

→ **Action:** Create or update docs in `Docs/guides/`

### 4. **Determine Agents Folder Updates**

**Update Existing Skills/Roles:**

- Missing "Common Pitfalls" section?
- Process steps incomplete or unclear?
- "Use when:" criteria too narrow?
- Examples needed?

**Create New Skills:**

- Did you learn a specialized technique?
- Was there a workflow not covered by existing prompts?
- Pattern that should be reusable?

→ **Action:** Update or create `.github/agents/skills/` or `.github/agents/roles/`

### 5. **Create Actionable Artifacts**

For each finding, determine:

- **Type:** Documentation update, new skill, modified role, new example
- **Location:** Which file to create/update
- **Content:** The specific insight or guidance
- **Priority:** Critical, High, Nice-to-have

Format as:

```
- [TYPE] Location: Specific change needed
  Reason: Why this matters
  Example: Concrete example (if relevant)
```

Common Patterns to Look For:

- **Repeated Questions:** If you asked something multiple times → document it
- **Trial & Error:** Time spent debugging → add to Common Pitfalls
- **Assumptions:** Things you assumed but turned out different → clarify in docs
- **Context Switching:** Having to jump between multiple docs/files → consolidate or create overview
- **Tool/API Behavior:** Unexpected behavior from libraries → add pattern/example to skills

Checklist:

- [ ] Conversation recapped in 2-3 sentences
- [ ] 3+ learnings extracted (technical, process, or domain)
- [ ] Docs gaps identified and prioritized
- [ ] Agents folder updates planned with specific locations
- [ ] Each update has a concrete reason attached
