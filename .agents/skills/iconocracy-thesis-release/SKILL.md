---
name: iconocracy-thesis-release
description: 'End-to-end recurring release workflow for the ICONOCRACY thesis repository (anavvanzin/iconocracy-corpus): parallel read-only PR triage, sequential conflict-safe consolidation onto a release branch, stale corpus count reconciliation (preserving dated analytical snapshots), full schema/pytest/Node verification, DOCX rebuild with in-place Drive sync, and GitHub consolidation PR (or verified git bundle fallback) with superseded PR cleanup. Use when open PRs accumulate, before thesis milestones, or when the user asks to consolidate PRs, reconcile thesis counts, run the full test suite, and sync the thesis DOCX.'
---
# ICONOCRACY Thesis Release & PR Consolidation

## Overview

Packages the recurring thesis release cycle for `anavvanzin/iconocracy-corpus`:
parallel read-only PR triage, one user approval gate, sequential conflict-safe
integration onto a consolidation branch, stale corpus count reconciliation,
full schema/Python/Node verification, DOCX rebuild with in-place Google Drive
sync, and GitHub consolidation PR creation with superseded PR cleanup.

## Dependencies

This skill orchestrates existing installed skills rather than reimplementing them:

- **`github`**: listing/diffing PRs, pushing feature branches, creating the consolidation PR, checking CI, and closing superseded PRs with explanatory comments.
- **`compilar-tese`**: running `make -C vault/tese bib-check && make -C vault/tese docx`, verifying `word/document.xml`, and updating Drive `tese_completa.docx` in place (with backup first; never moving the 7 protected IDs).
- **`git-bundle-handoff`**: fallback whenever `git push` returns HTTP 403 in a remote VM (create bundle, verify in clean clone, upload to Drive, hand off copy-paste commands).
- **`gdrive`**: downloading the Drive DOCX backup before in-place update and verifying uploads via `gdrive readonly info --json`.

## Quick Start

```bash
# 1. Snapshot open PRs to a JSON file (--limit is required)
uv run scripts/thesis_release_helper.py pr-snapshot \
  --repo anavvanzin/iconocracy-corpus --limit 30 --output /tmp/pr_snapshot.json

# 2. Audit live corpus counts vs. manuscript & vault mirrors
uv run scripts/thesis_release_helper.py audit-counts \
  --repo-root /home/antigravity/iconocracy-corpus --output /tmp/counts_audit.json

# 3. Verify canonical JSONL integrity after merges or conflict resolution
uv run scripts/thesis_release_helper.py verify-jsonl \
  --jsonl /home/antigravity/iconocracy-corpus/data/processed/records.jsonl \
  --output /tmp/jsonl_check.json
```

## Utility Scripts

All commands run via `uv run scripts/thesis_release_helper.py <subcommand>` using Python stdlib only and write JSON (`indent=2`) to `--output` (stdout prints only a one-line status message).

### `pr-snapshot`
Captures open PR metadata via `gh pr list --json` into a triage manifest file.
- Required: `--repo OWNER/REPO`, `--limit N` (explicit, no silent cap), `--output PATH`
- Optional: `--state open|closed|merged|all` (default: `open`)

### `audit-counts`
Reads live counts from `data/processed/records.jsonl`, `data/processed/purification.jsonl`, and `site/data/stats.json`, then scans `tese/manuscrito/` (canonical) and `vault/tese/` (Obsidian mirrors) for stale counts (`336`, `331`, misstated `286`) and 4-regime phrasing (`quatro regimes`, `quarto regime`).
- Required: `--repo-root PATH`, `--output PATH`
- Optional: `--manuscrito-dir tese/manuscrito`

### `verify-jsonl`
Validates a JSONL ledger: checks for git merge conflict markers (`<<<<<<<`, `=======`, `>>>>>>>`), valid JSON on every line, unique IDs, and optional expected line count. Exits `1` on any defect.
- Required: `--jsonl PATH`, `--output PATH`
- Optional: `--id-field item_id` (default: `item_id`), `--expected-count N`

## Workflow

### 1. Snapshot & Parallel Read-Only Triage
1. Run `pr-snapshot` and `audit-counts` via `uv run`, writing outputs to `<ART>/scratch/`.
2. Partition open PRs into up to **4 disjoint domains** (e.g., thesis/docs PRs, infra/audit PRs, corpus/data PRs, plus test-readiness audit) and dispatch parallel **read-only** `self` subagents (`inherit` workspace).
   - **Strict rule:** subagents must NEVER run `git checkout`, `git merge`, or edit files in the shared workspace.
3. Classify every PR as one of: `MERGE_AS_IS`, `MERGE_WITH_FIX`, `CHERRY_PICK`, `KEEP_DRAFT`, or `CLOSE_SUPERSEDED`.

### 2. Approval Gate (Pause Once)
Present a concise triage table (PR #, verdict, conflict/fix notes) plus the stale-count reconciliation plan to the user. Wait for **one explicit approval** before performing merges, Drive updates, consolidation PR creation, or closing superseded PRs.

### 3. Sequential Consolidation on a Release Branch
1. Fetch target PR branches and create/checkout `reconcile/main-<YYYY-MM-DD>` from `main`.
2. Merge `MERGE_AS_IS` PRs first, then `MERGE_WITH_FIX` and `CHERRY_PICK` items.
3. **Conflict policy:**
   - **Mechanical conflicts** (e.g., adjacent lines in `data/processed/records.jsonl` with disjoint `item_id`s): resolve automatically keeping both records, then run `verify-jsonl`.
   - **Substantive manuscript or code conflicts:** stop, show the exact hunk to the user, and wait for guidance.

### 4. Stale Counts Reconciliation
1. Review `counts_audit.json`. Update live ledger counts in canonical `tese/manuscrito/` (e.g., `Introducao_rev.md`, `Capitulo4_metodologia.md`, `Capitulo6_analise_quantitativa.md`, `Conclusao.md`, `sumario_iconocracia.md`).
2. **Never corrupt dated analytical tables:** preserve dated snapshot tables/percentages (e.g., `2026-09-21` distributions summing to 336) and state the current ledger count alongside the dated analytical snapshot.
3. Note any `vault/tese/` mirror drift in the final report (do not silently overwrite Obsidian mirrors unless asked).

### 5. Full Validation
1. Ensure minimal test packages (`jsonschema>=4.23,<5`, `referencing>=0.35,<1`, `pytest>=8.0`, `requests>=2.31`, `pyyaml>=6.0`, `python-docx>=1.1`, `google-genai`) are available.
2. Run:
   - `verify-jsonl` on `data/processed/records.jsonl`
   - `python3 tools/scripts/validate_schemas.py data/processed/records.jsonl --schema master-record`
   - `python3 -m pytest tests/ -q`
   - Repo Node tests (e.g., `node --experimental-vm-modules --test tests/test_gemini_territorial_attribution.mjs` and `node --test tests/relatorio/cover.test.cjs tests/relatorio/snapshot.test.cjs`)
3. **Any failure:** stop immediately, report the exact failure output, and wait for user guidance before rebuilding DOCX or opening the PR.

### 6. Rebuild DOCX & In-Place Drive Sync
Follow `compilar-tese`:
1. Run `make -C vault/tese bib-check && make -C vault/tese docx` (install `pandoc` via `sudo apt-get install -y pandoc` if missing).
2. Verify key phrases in `unzip -p tese/tese_completa.docx word/document.xml` and re-run `tests/test_thesis_build.py`.
3. Back up Drive `tese_completa.docx` (`1KxZgWvJ46aUZPgDvHb7ZabAC2-klfjE0`) with `gdrive readonly download ... --out <backup>`. Only after the backup succeeds, run `gdrive mutate update` in place (preserving link/ID/permissions).

### 7. Publish Consolidation PR & Clean Up
1. Push `reconcile/main-<YYYY-MM-DD>` (never direct push to `main`) and open a single consolidation PR via `github`. Bookmark the PR in an actionable `.url.json` artifact (`UserFacing: true`).
2. Close approved `CLOSE_SUPERSEDED` PRs with explanatory comments citing the consolidation PR (or original merged PR). Leave `KEEP_DRAFT` PRs untouched.
3. Remind the user to merge the consolidation PR using **Create a merge commit** (not Squash) so GitHub automatically marks all integrated PRs as merged.
4. **HTTP 403 push fallback:** if `git push` returns HTTP 403, do **not** close superseded PRs yet; invoke `git-bundle-handoff` to create, verify, and upload a bundle to Drive (`00_Mapa_e_Gestao_da_Tese`, `1ORO-hboK3n6Y4FVIYsuT5LLBtVg9QkVo`) and hand off copy-paste commands.

## Rate Limiting

- All GitHub and Google Drive API calls go through the official `gh` and `gdrive` CLIs (covered by the `github` and `gdrive` skills).
- Cap parallel read-only subagents at **4 concurrent domains** to avoid GitHub secondary rate limits.
- Always pass `--omit-permissions` on large `gdrive readonly search` calls.

## Common Mistakes

- **Editing files inside parallel subagents:** Subagents share the same `inherit` workspace — concurrent `git checkout` or edits corrupt the working tree. Keep parallel subagents strictly read-only; merge sequentially as coordinator.
- **Overwriting dated statistical tables:** Changing `336` to `337` inside a dated `2026-09-21` table breaks internal sums (e.g., `164 + 103 + 54 + 15 = 336`, `76/336 = 22.6%`). Reconcile live ledger counts alongside the dated analytical snapshot instead.
- **Squash-merging the consolidation PR:** Squashing drops the integrated branch SHAs, leaving integrated PRs open on GitHub instead of auto-closing them as merged. Always advise **Create a merge commit**.