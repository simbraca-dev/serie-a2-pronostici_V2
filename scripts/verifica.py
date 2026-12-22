"""Prova il modello sul passato: ogni giornata e' pronosticata usando solo le precedenti."""
import json
from datetime import date
from pathlib import Path
import modello

partite = modello.giocate(json.loads(
    (Path(__file__).resolve().parent.parent / "data/calendario.json").read_text(encoding="utf-8")))


def prova(prima=6, **kw):
    ok = casa = n = err = err0 = 0
    for g in sorted({p["giornata"] for p in partite if p["giornata"] >= prima}):
        for p in [x for x in partite if x["giornata"] == g]:
            storia = [x for x in partite if x["data"] < p["data"]]
            f = modello.stima_forze(storia, date.fromisoformat(p["data"]), **kw)
            pc = f["media"] + f["campo"]/2 + f["att"].get(p["casa"], 0) - f["dif"].get(p["ospite"], 0)
            po = f["media"] - f["campo"]/2 + f["att"].get(p["ospite"], 0) - f["dif"].get(p["casa"], 0)
            vero = p["pc"] - p["po"]
            n += 1; ok += (pc > po) == (vero > 0); casa += vero > 0
            err += abs(pc - po - vero); err0 += abs(3 - vero)
    return n, ok, casa, err / n, err0 / n


if __name__ == "__main__":
    n, ok, casa, e, e0 = prova()
    print(f"Partite provate: {n}")
    print(f"Vincente indovinata: {ok} ({ok/n:.0%}) - puntando sempre sulla squadra di casa: {casa/n:.0%}")
    print(f"Errore medio sullo scarto: {e:.1f} punti (senza modello: {e0:.1f})")
