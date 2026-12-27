# FireRed Expansion Hack Pokédex

Generated from `/home/aatrox/decomps/pokeemerald-decap-2` using Porydex / Pokémon Showdown Pokédex UI (based on `nulldex-main`).

## Run locally

- Windows: double-click `start_dex.bat` (or run `python serve_dex.py 8000`)
- WSL / Linux:
  ```bash
  python3 serve_dex.py 8000
  ```
Then open <http://127.0.0.1:8000/> in your browser.

## Regenerate after ROM edits

Whenever you modify Pokémon stats, learnsets, TMs, moves, abilities, items, or wild encounters in `pokeemerald-decap-2`, re-run in WSL:

```bash
python3 /mnt/e/nulldex-main/hackdex/generate_dex.py
```

Pass `--skip-encounters` if you want to skip overwriting `data/encounters.js`.
