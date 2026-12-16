#!/usr/bin/env python3
"""Stop hook: impedisce a Claude Code di fermarsi finché PIANO_V1.md ha punti
NON FATTO o PARZIALE che può completare da solo.
- Esce con codice 2 (manda Claude a lavorare) se restano punti aperti.
- Esce con 0 (può fermarsi) se restano solo punti DA PROVARE SU WINDOWS o chiusi.
- Per fermarlo apposta crea il file .claude/PAUSA (poi cancellalo).
Claude Code limita comunque i blocchi consecutivi: se si ferma, scrivi
"Riprendi dal primo punto non completato del contratto"."""
import os
import sys

root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
if os.path.exists(os.path.join(root, ".claude", "PAUSA")):
    sys.exit(0)
try:
    with open(os.path.join(root, "PIANO_V1.md"), encoding="utf-8") as f:
        righe = f.read().splitlines()
except OSError:
    sys.exit(0)

aperti = []
for r in righe:
    if not r.startswith("|") or r.startswith("|---"):
        continue
    celle = [c.strip() for c in r.strip("|").split("|")]
    if len(celle) < 2:
        continue
    stato = celle[1].upper()
    if "NON FATTO" in stato or "PARZIALE" in stato:
        aperti.append(celle[0])

if aperti:
    sys.stderr.write(
        "Non fermarti: restano punti aperti in PIANO_V1.md che puoi fare da solo:\n- "
        + "\n- ".join(aperti[:12])
        + "\nPrendi il primo, correggi, testa, commit, push, aggiorna PIANO_V1.md. "
        "Fermati solo per un collaudo Windows o un via libera dell'utente.\n"
    )
    sys.exit(2)
sys.exit(0)
