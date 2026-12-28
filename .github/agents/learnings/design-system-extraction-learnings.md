# Design System Extraction: Learnings & Patterns

**Project:** Extract frontend styling into centralized design system with colocated component styles  
**Result:** 27 components refactored + 5 documentation guides + 100% build passing  
**Phases:** 4 complete (Foundation → Extraction → Verification → Documentation)

---

## Key Learnings

### Technical Patterns

**1. Atomic Token Architecture Works**

- 8 focused token files (colors, spacing, typography, etc.) scale better than monolithic definitions
- Token accessors (`getColor()`, `getSpacing()`) provide type-safe access and prevent hardcoding
- Composition utilities (`flexCenter`, `textTruncate`, `mergeStyles`) eliminate boilerplate

**Pattern:** Atomic modules with single responsibility > monolithic utility files

**2. Colocated Component Styles Enable Maintenance**

- `Component.tsx` + `Component.styles.ts` in same folder makes styles discoverable
- Enables atomic deletions (component + styles deleted together, no orphaned CSS)
- Reviewable together in PRs

**Pattern:** Colocation > global stylesheets for component-scoped concerns

**3. Type Safety at Token Layer Matters**

- Using `createComponentStyles()` wrapper validates style objects at compile time
- TypeScript keyof guards on token accessors catch typos early
- Prevents design drift from hardcoded values

**Pattern:** Type-safe wrapper > trust developers to hardcode correctly

### Documentation Process Insights

**1. Documentation-Writer Prompt Was Critical**

- Following structure (70-150 lines, philosophy vs guides, no README in subdirs) dramatically improved quality
- Forced us to avoid duplication by thinking about document locations upfront
- "One concern per guide" principle prevents information overload

**Outcome:** Project guidance was discoverable, focused, and maintained project standards

**2. Splitting Large Docs into Focused Guides**

- Initial component-styles-guide.md was 240+ lines → split into 2 guides (85 + 120 lines)
- Each guide now fits in one sitting, single concern
- Cross-linking via "Next Steps" keeps guides connected

**Pattern:** If doc > 150 lines, ask "Can this be split by concern?"

**3. Lint Rules Caught Real Issues**

- Markdownlint's `fenced-code-language` rule forced language tags on code blocks
- Without language tags, syntax highlighting doesn't work in viewers
- Batch fixing was more efficient than fixing one-by-one

**Pattern:** Lint docs early, batch fix common issues

### Domain/Project Insights

**1. No README.md in Subdirectories (Project Convention)**

- Initially created `Docs/guides/frontend/styling/README.md` → user corrected
- Root README is the only allowed README (project policy)
- Guides must be discoverable through parent structure, not local README files

**Documentation:** This constraint belongs in documentation-writer.prompt.md or as project policy doc

**2. Import Patterns Matter More Than Expected**

- Developers need clear guidance on `@/shared/styles` main barrel vs. internal paths
- Common mistake: importing from `@/shared/styles/functions/tokenAccessors` instead of main barrel
- Added "Styling Imports" section to import-patterns.md to centralize guidance

**Pattern:** When pattern appears in multiple guides, consolidate in architecture guide

**3. Batch Operations on Similar Files Are Efficient**

- Component style extraction benefited from batch patterns (same `.styles.ts` structure × 27 components)
- Batch lint fixes faster than individual fixes
- But batch refactoring requires careful line-by-line verification (formatting variations)

**Pattern:** Parallel reads/writes > sequential for independent tasks

---

## Documentation Gaps Identified

**Priority: High**

- [ ] **Design System Extraction Methodology** (`Docs/guides/frontend/design-system-extraction.md`)
  - When to extract vs. leave inline
  - Step-by-step pattern for future refactoring
  - Checklist for verification (build, lint, no regressions)

**Priority: Medium**

- [ ] **Project Documentation Standards** (Update or create)
  - Document the "no README in subdirectories" rule
  - Line limits (70-150 for guides, 60-100 for strategy)
  - When to create philosophy vs. guide vs. spec

- [ ] **Common Documentation Pitfalls** (`Docs/documentation/common-pitfalls/documentation-pitfalls.md`)
  - Duplication (having same content in multiple places)
  - Files too long (hard to search, read in one sitting)
  - Broken cross-references
  - Missing code language tags in markdown

**Priority: Nice-to-have**

- [ ] **Token Addition Guide** (`Docs/guides/frontend/styling/adding-design-tokens.md`)
  - How to add new color, spacing, or typography token
  - Where to define (tokens/file) vs. where to use (component styles)
  - Verification steps

---

## Agents Folder Recommendations

### Update Existing

**1. Update `documentation-writer.prompt.md`**

- Add: "Do not create README.md in subdirectories" to Rules section
- Add: Example of proper 70-150 line guide structure
- Add: Design System documentation as a use case

**2. Create `design-system-extraction.skill.md`** (New Skill)

- Purpose: Methodical extraction of inline styles into design system
- When to use: Refactoring existing component styles, setting up new design system
- Pattern: Token definition → Accessors → Component extraction → Documentation
- Includes: Batch pattern examples, verification checklist, common mistakes
- Links: Point to design-tokens-guide and component-styles-guide

**3. Create `documentation-pitfalls.skill.md`** (New Skill)

- Purpose: Avoid common documentation mistakes
- Pitfalls: Duplication, oversizing, broken references, lint errors
- For each: Example problem, solution, prevention pattern

### Potential New Roles

- **Design System Architect** — Lead design system refactoring (if similar work needed)
  - Prerequisite: Read design-system-extraction skill
  - Scope: Defining tokens, extraction pattern, documentation structure

---

## Metrics & Outcomes

| Metric                           | Value                                                                                                     |
| -------------------------------- | --------------------------------------------------------------------------------------------------------- |
| **Components Refactored**        | 27                                                                                                        |
| **Inline Styles Extracted**      | 131+                                                                                                      |
| **Token Categories**             | 8 (colors, spacing, typography, borderRadius, sizes, shadows, gradients, zIndex)                          |
| **Composition Utilities**        | 7 (flexCenter, flexSpaceBetween, textTruncate, textTruncateLines, fullscreen, disabledStyle, mergeStyles) |
| **Documentation Guides Created** | 5 (design-tokens, component-styles, style-composition, styling-philosophy, implementation updates)        |
| **Guide Average Length**         | 105 lines (within 70-150 target)                                                                          |
| **Build Status**                 | ✅ Passing (4.08s)                                                                                        |
| **Lint Status**                  | ✅ Passing (all MD040 errors fixed)                                                                       |

---

## Recommended Next Steps

**Immediate (If Needed):**

1. Create design-system-extraction.skill.md for future refactoring work
2. Document "no README in subdirectories" project convention formally

**Medium Term:** 3. Create "Adding Design Tokens" guide for developers adding new tokens 4. Consider dark mode theming layer (identified but not implemented)

**Long Term:** 5. Design token documentation site (CSS custom properties layer) 6. Theming generator tool for new themes/brands
