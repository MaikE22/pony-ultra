# PONY-ULTRA 3.6 — Repository Guidelines for GitHub Copilot

- **Runtime:** Python 3.13 pure standard library (`pony_engine/`, `scripts/`, `tests/`). Do not introduce heavy external ML/DL dependencies.
- **Verification:** Run `python -m unittest discover -s tests -v` after every change. All unit tests must pass with zero skips or relaxed assertions.
- **Domain Invariants (`FT_90`):**
  - Strictly enforce full-time 90-minute markets (`01`–`40` in `pony_engine/catalog_40.py`); 1H, 2H, and HT/FT markets are prohibited.
  - Never rank, select, or break ties using bookmaker odds or Expected Value (EV), and never emit stake/bankroll advice.
  - Keep `NULL != 0` epistemic tags (`EXTRACTED`, `INFERRED`, `AMBIGUOUS`, `NO_DISPONIBLE`, `CALCULATED`).
- **Security:** Never commit `.env`, API tokens, SQLite WAL/backup files, or runtime match folders (`runs/`).
