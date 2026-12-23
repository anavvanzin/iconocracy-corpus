# AGENTS.md — ICONOCRACY Quick Reference

> **This is the quick-reference card.** For full architecture, mode routing, hooks, skills, terminology tables, known data issues, and corpus parameters, see [`CLAUDE.md`](CLAUDE.md).

## Canonical Field Ownership (audit 2026-08-12)

| Field family | Authority | Current count |
|---|---|---|
| Identity, evidence, description, IconoCode claims | `data/processed/records.jsonl` | 337 items |
| Endurecimento observations and coding provenance | `data/processed/purification.jsonl` | 286 rows |
| Raw binary identity and storage | `data/raw/drive-manifest.json` + Drive | manifest |
| Catalogue navigation | `vault/candidatos/` | auxiliary mirror |

`corpus-data.json`, SQLite, CSV, dashboards, and release bundles are disposable
projections. See `docs/adr/006-canonical-field-ownership-and-projections.md`.

## Environment

```bash
conda activate iconocracy
python tools/scripts/<script>.py           # always from repo root
pytest tests/                              # full suite (~24 test files)
```

> **Cloud Agent note:** the Cursor Cloud environment has **no conda**. It mirrors CI:
> system Python 3.12 with dependencies installed via `pip install --user` (user site,
> auto-imported by `python3`). There is no conda env to activate — run scripts directly
> with `python tools/scripts/<script>.py` and tests with `python -m pytest tests/`.
> Console scripts live in `~/.local/bin` (not on PATH), so invoke tools through
> `python -m <tool>` (e.g. `python -m pytest`). `pandoc` is preinstalled for
> `make -C vault/tese docx`; full-thesis **PDF** additionally needs a LaTeX/TeX Live install.

## Essential Commands

```bash
# Validation (CLAUDE.md §Quick Commands for full list)
python tools/scripts/validate_schemas.py
python tools/scripts/validate_schemas.py data/processed/records.jsonl --schema master-record --verbose
python tools/scripts/check_thesis_terms.py   # forbidden terms + misattributions

# Export diff (run before touching corpus-data.json)
python tools/scripts/records_to_corpus.py --diff

# Vault sync
python tools/scripts/vault_sync.py status|sync|pull|push|diff

# Endurecimento coding
python tools/scripts/code_purification.py --status
python tools/scripts/code_purification.py --item ID|--batch SIGLA|--export-csv

# Thesis compilation
make -C vault/tese/ docx     # full thesis → DOCX
make -C vault/tese/ pdf      # full thesis → PDF (requires LaTeX)

# Release gate (run in this order before HF release)
python tools/scripts/validate_schemas.py
python tools/scripts/code_purification.py --status
python tools/scripts/vault_sync.py status
python tools/scripts/records_to_corpus.py --diff
python tools/scripts/build_hf_release.py
```

## Guardrails

- Atribuições territoriais, políticas e institucionais seguem o [critério transversal de 2026-10-29](docs/methodology/atribuicao-territorial-politica-institucional.md), da seleção à revisão. Explicitar a relação e o alcance da fonte: autoria, produção, guarda, tema, encomenda, jurisdição, circulação e recepção não se substituem. `place_hint`/`country`/prefixo de ID não provam nacionalidade do objeto nem pertinência ao núcleo Brasil 1822–1922. Lacuna limita a afirmação, sem excluir o item do catálogo ou provar ausência histórica; preservar o legado e registrar propostas de revisão por ID.
- `tese/manuscrito/*_original` is read-only; work on `*_rev` copies
- `data/raw/` is metadata-only in git (ADR-001); binaries on Google Drive
- Never edit `corpus/corpus-data.json` directly — use Python scripts
- All Codebook v2 allegory fields (`subtipo`, `familia_alegorica`, `vetor_colonial`, `hipotese_racial`) nest under `"purificacao"` in the public canonical `data/processed/records.jsonl`; they are intentionally omitted from the streamlined `corpus/corpus-data.json` projection
- Vault notes: `XX-NNN Title.md` (e.g., `FR-013 Déclaration des droits.md`) in Obsidian Flavored Markdown
- `vault_backup.py` for snapshots; never mix backups on `main`
- `python tools/scripts/validate_schemas.py` must pass before any commit

## Traceability

Every corpus item must exist in three places: (1) Google Drive + `data/raw/drive-manifest.json`, (2) `vault/candidatos/XX-NNN Title.md`, (3) `data/processed/records.jsonl`.

## Canonical Terminology

- **iconometria** — framework guarda-chuva (medição/análise de padrões iconográficos); `iconometria ⊇ endurecimento` (decisão 2026-07-11)
- **endurecimento** — eixo de fixidez dentro da iconometria; NEVER "hardening" / "embrutecimento"; o campo de dados `endurecimento_score` foi **removido definitivamente** em 2026-09-24 (ver `docs/decisions/2026-09-24-remocao-definitiva-do-campo.md`) — a codificação vigente é o **inventário verbal de atributos** sobre os 10 indicadores ordinais
- **Contrato Sexual Visual**, **Feminilidade de Estado**, **Contrato Racial Visual**, **Purificação Clássica** — original thesis concepts (Vanzin 2026)
- **Pathosformel**, **Zwischenraum**, **Nachleben** — always in German (Warburg)
- Citations: ABNT NBR 6023:2025; Mondzain = 2002 edition
- 10 purification indicators (ordinal 0–3) + 3 iconocratic regimes → see [`CLAUDE.md`](CLAUDE.md)
- Thesis title: *Do Mármore à Margem*. Regimes: **3** (Fundacional, Normativo, Militar); contra-alegoria is a `teste_critico`, **not** a 4th regime
- Public site stats (`site/data/stats.json`, Dec 2026): 337 total, 332 com imagem, 53 BR 1822–1922 — re-check before citing counts
- Thesis build: `make -C vault/tese bib-check && make -C vault/tese docx` (there is no `tools/scripts/compile_thesis.py`)
