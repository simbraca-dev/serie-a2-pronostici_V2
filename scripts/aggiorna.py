"""Scarica i dati LNP, aggiorna la classifica e scrive i pronostici del prossimo turno.

Uso: python scripts/aggiorna.py            (scarica e calcola)
     python scripts/aggiorna.py --offline  (usa solo i dati gia' in data/)
"""
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import modello

BASE = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SITO = "https://www.legapallacanestro.com"
FEED = "https://lnpstat.domino.it/getstatisticsfiles"  # fonte usata dalla pagina calendario
ROMA = ZoneInfo("Europe/Rome")


def leggi(nome, default):
    f = BASE / "data" / nome
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default


def scrivi(nome, dati):
    testo = json.dumps(dati, ensure_ascii=False, indent=1) + "\n"
    (BASE / "data" / nome).write_text(testo, encoding="utf-8")


def scarica(url, params=None):
    import requests
    for tentativo in range(4):
        try:
            r = requests.get(url, params=params, timeout=30, headers={
                "User-Agent": "Mozilla/5.0 (pronostici-a2)",
                "Referer": SITO + "/", "Origin": SITO})
            r.raise_for_status()
            return r
        except requests.RequestException:
            if tentativo == 3:
                raise
            time.sleep(3 * 2 ** tentativo)


def converti(g):
    """Una partita del feed LNP nel formato interno."""
    gg, mm, aa = g["date"].split("/")
    finita = g["game_status"] == "finished"
    return {
        "id": g["gameid"], "giornata": int(g["round"]),
        "data": f"{aa}-{mm}-{gg}", "ora": g["time"],
        "casa": str(g["teamid_home"]), "nome_casa": g["teamname_home"].strip(),
        "ospite": str(g["teamid_away"]), "nome_ospite": g["teamname_away"].strip(),
        "pc": int(g["score_home"]) if finita else None,
        "po": int(g["score_away"]) if finita else None,
    }


def scarica_calendario(vecchio, oggi):
    per_giornata = {}
    for p in vecchio:
        per_giornata.setdefault(p["giornata"], []).append(p)
    limite = (oggi - timedelta(days=14)).isoformat()
    tutte = []
    for n in range(1, CFG["giornate"] + 1):
        note = per_giornata.get(n, [])
        if note and all(p["pc"] is not None and p["data"] < limite for p in note):
            tutte += note        # giornata chiusa da tempo: non serve riscaricarla
            continue
        righe = scarica(FEED, {"task": "schedule", "year": CFG["stagione"],
                               "league": CFG["lega"], "round": n}).json()
        if not righe and note:
            raise RuntimeError(f"Giornata {n}: risposta vuota dal sito LNP")
        tutte += [converti(g) for g in righe]
        time.sleep(0.3)
    if not tutte:
        raise RuntimeError("Calendario vuoto: controlla 'stagione' in config.json")
    return tutte


COL = {"r2": 4, "t2": 5, "r3": 7, "t3": 8, "rl": 10, "tl": 11}


def tabella_squadre(html, partite):
    from bs4 import BeautifulSoup
    gare = {}
    for p in modello.giocate(partite):
        for t in (p["casa"], p["ospite"]):
            gare[t] = gare.get(t, 0) + 1
    out = {}
    for tr in BeautifulSoup(html, "html.parser").find("table").find_all("tr"):
        a, celle = tr.find("a"), tr.find_all("td")
        if not a or len(celle) != 22:
            continue
        t = a["href"].rstrip("/").split("/")[-1]
        v = [int(c.get_text(strip=True)) for c in celle[1:]]
        riga = {k: v[i - 1] for k, i in COL.items()}
        if 2 * riga["r2"] + 3 * riga["r3"] + riga["rl"] != v[0]:
            raise RuntimeError("Le colonne della tabella statistiche sono cambiate")
        out[t] = {"g": gare.get(t, 1), **riga}
    if len(out) < 10:
        raise RuntimeError("Tabella statistiche squadra non riconosciuta")
    return out


def tabella_giocatori(html):
    from bs4 import BeautifulSoup
    out = []
    for tr in BeautifulSoup(html, "html.parser").find_all("tr"):
        c = tr.find_all("td")
        m = re.match(r"([\d.]+)\s*\((\d+)\)", c[3].get_text(strip=True)) if len(c) == 4 else None
        if m and c[2].find("a"):
            out.append({"nome": c[1].get_text(" ", strip=True),
                        "squadra": c[2].find("a")["href"].rstrip("/").split("/")[-1],
                        "valutazione": float(m[1]), "presenze": int(m[2])})
    if len(out) < 20:
        raise RuntimeError("Classifica individuale non riconosciuta")
    return out


def scarica_statistiche(partite):
    n = CFG["id_statistiche"]
    s = f"{SITO}/serie/1/statistiche/regular/{n}/"
    return {
        "attacco": tabella_squadre(scarica(s + "o").text, partite),
        "difesa": tabella_squadre(scarica(s + "d").text, partite),
        "giocatori": tabella_giocatori(
            scarica(f"{SITO}/serie/1/leaders/regular/{n}/valu_avg_merged").text),
    }


def prossimo_turno(partite, oggi):
    """Prima giornata con partite ancora da giocare, piu' gli eventuali recuperi nel mezzo."""
    da_giocare = [p for p in partite if p["pc"] is None and p["data"] >= oggi.isoformat()]
    if not da_giocare:
        return None, []
    def centro(n):
        return median(date.fromisoformat(p["data"]).toordinal()
                      for p in partite if p["giornata"] == n)
    giornate = {p["giornata"] for p in da_giocare}
    # Una giornata di cui resta solo un rinvio ha il "centro" nel passato.
    vive = [n for n in giornate if centro(n) >= oggi.toordinal() - 2] or giornate
    turno = min(vive, key=lambda n: (centro(n), n))
    fine = max(p["data"] for p in da_giocare if p["giornata"] == turno)
    scelte = [p for p in da_giocare if p["giornata"] == turno
              or (p["data"] <= fine and centro(p["giornata"]) < centro(turno))]
    return turno, sorted(scelte, key=lambda p: (p["data"], p["ora"], p["id"]))


def calcola(partite, stat, adesso):
    turno, prossime = prossimo_turno(partite, adesso.date())
    righe = []
    if prossime and modello.giocate(partite):
        forze = modello.prepara(partite, stat, adesso.date())
        for p in prossime:
            pc, po = modello.punteggio(*modello.pronostica(forze, p["casa"], p["ospite"]))
            righe.append({"giornata": p["giornata"], "data": p["data"], "ora": p["ora"],
                          "casa": p["nome_casa"], "ospite": p["nome_ospite"],
                          "pc": pc, "po": po})
    return {"giornata": turno, "aggiornato": adesso.strftime("%Y-%m-%dT%H:%M"), "partite": righe}


def main():
    adesso = datetime.now(ROMA)
    partite, stat = leggi("calendario.json", []), leggi("statistiche.json", None)
    errore = None
    if "--offline" not in sys.argv:
        partite = scarica_calendario(partite, adesso.date())
        scrivi("calendario.json", partite)
        try:
            stat = scarica_statistiche(partite)
            scrivi("statistiche.json", stat)
        except Exception as e:   # il pronostico esce lo stesso, con le ultime statistiche buone
            errore = e
    nomi = {p["casa"]: p["nome_casa"] for p in partite}
    tab = modello.classifica(partite, CFG["penalizzazioni"])
    scrivi("classifica.json", [{"squadra": nomi.get(r["id"], r["id"]), **r} for r in tab])
    out = calcola(partite, stat, adesso)
    (BASE / "site" / "pronostici.js").write_text(
        "window.PRONOSTICI = " + json.dumps(out, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8")
    print(f"Giornata {out['giornata']}: {len(out['partite'])} pronostici")
    for p in out["partite"]:
        print(f"  {p['casa']} - {p['ospite']}  {p['pc']}-{p['po']}")
    if errore:
        print(f"::warning::Statistiche non aggiornate, uso le ultime salvate: {errore}")


if __name__ == "__main__":
    main()
