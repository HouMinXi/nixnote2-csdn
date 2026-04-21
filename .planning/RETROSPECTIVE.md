# Retrospectives

## v1.1 — CSDN 发布质量提升 (2026-04-17 → 2026-04-21)

### What Went Well

- **Three-cycle review protocol** kept bugs out of master. Phase 9's `--yes` flag went through 9 passes; C1P3 found the legacy path warning gap that would have silently swallowed user intent.
- **GSD workflow discipline** (discuss → review → plan --reviews → verify-work before advancing) caught Phase 8 UAT gaps before Phase 9 started.
- **Direct SQLite approach** proved correct — no YARLE/Node.js dependency, headless extraction works reliably.
- **`SelectorError` + `check-selectors`** (Phase 8) made Phase 9's metadata panel additions safe to build on — known-good selector foundation.

### What Was Harder Than Expected

- **CSDN DOM instability**: The AI assistant bubble and upload modal intercept regular Selenium clicks; required Escape + JS click workaround (Phase 5, re-validated Phase 8).
- **Worktree merge complexity**: Phase 10 executor created a nested worktree (`docs/phase-10-readme`) per CLAUDE.md rules. The outer agent worktree only held SUMMARY.md; required two separate merges and manual `git worktree remove --force` cleanup.
- **Three-cycle review C1 reset**: Phase 9 adversarial-qe C1P3 found the legacy path silent-ignore issue → reset to C1. Additional 3 passes added. Expected: 9 passes. Actual: 12 passes.

### Patterns to Carry Forward

- **Wave 0 DOM inspection gate**: Always validate live CSDN DOM before writing Selenium code. Saved repeated rework in Phases 4, 5, 8, 9.
- **`--yes` / `interactive` dual-axis**: The `create_missing_columns` + `interactive` parameter pair (Phase 9) generalizes well for any future metadata panel interaction that needs both script and interactive modes.
- **Docstring as contract**: Phase 9 `_set_categories` docstring with Args + Flow section served as executable spec during three-cycle review — reviewers checked implementation against the documented flow, not against assumptions.

### Metrics

| Metric | Value |
|--------|-------|
| Phases | 10 |
| Plans | 20 |
| Tasks | ~34 |
| Test suite at close | 240 tests passing |
| Three-cycle reviews | 3 (Phases 5, 9 — full; Phase 8 — abbreviated) |
| Total review passes | 12 (Phase 9, C1 reset) |
| Days elapsed | 4 (2026-04-17 → 2026-04-21) |

---
