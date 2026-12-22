"""Modello di pronostico Serie A2.

1. Forza d'attacco e di difesa di ogni squadra, stimate insieme su tutti i
   risultati (tiene conto degli avversari affrontati e del fattore campo);
   le partite recenti pesano di piu'.
2. Statistiche di squadra offensive e difensive: correggono la parte di punti
   dovuta a percentuali al tiro insolitamente alte o basse.
3. Statistiche individuali: piccolo peso ai giocatori migliori di ogni squadra.
"""
from datetime import date
import numpy as np

EMIVITA = 90        # giorni dopo i quali una partita pesa la meta'
REGOLARIZZAZIONE = 8.0  # quanto le stime sono tirate verso la media
PESO_TIRO = 0.25    # quota della correzione sulle percentuali
PESO_GIOCATORI = 0.6  # punti per ogni deviazione standard di talento
MAX_GIOCATORI = 1.2


def giocate(partite):
    return [p for p in partite if p["pc"] is not None and p["po"] is not None]


def stima_forze(partite, oggi, emivita=EMIVITA, reg=REGOLARIZZAZIONE):
    """Regressione ridge: punti = media +/- campo/2 + attacco - difesa."""
    ids = sorted({p[k] for p in partite for k in ("casa", "ospite")})
    n, pos = len(ids), {t: i for i, t in enumerate(ids)}
    X, y, w = [], [], []
    for p in giocate(partite):
        eta = max(0, (oggi - date.fromisoformat(p["data"])).days)
        peso = 0.5 ** (eta / emivita)
        for att, dif, punti, campo in (
            (p["casa"], p["ospite"], p["pc"], 0.5),
            (p["ospite"], p["casa"], p["po"], -0.5),
        ):
            r = np.zeros(2 * n + 2)
            r[pos[att]], r[n + pos[dif]], r[2 * n], r[2 * n + 1] = 1, -1, 1, campo
            X.append(r); y.append(punti); w.append(peso)
    X, y, w = np.array(X), np.array(y, float), np.array(w)
    pen = np.full(2 * n + 2, reg)
    pen[2 * n] = 1e-6
    pen[2 * n + 1] = 5.0          # fattore campo: tirato verso 3 punti
    b = X.T @ (w * y)
    b[2 * n + 1] += 5.0 * 3.0
    s = np.linalg.solve(X.T @ (w[:, None] * X) + np.diag(pen), b)
    return {
        "media": s[2 * n], "campo": s[2 * n + 1],
        "att": {t: s[pos[t]] for t in ids},
        "dif": {t: s[n + pos[t]] for t in ids},
    }


def correzione_tiro(righe, k2, k3, kl):
    """Punti a partita attesi meno reali, con percentuali tirate verso la media."""
    tot = {c: sum(r[c] for r in righe.values()) for c in ("r2", "t2", "r3", "t3", "rl", "tl")}
    m2, m3, ml = tot["r2"] / tot["t2"], tot["r3"] / tot["t3"], tot["rl"] / tot["tl"]
    out = {}
    for t, r in righe.items():
        a2 = r["t2"] * (r["r2"] + k2 * m2) / (r["t2"] + k2)
        a3 = r["t3"] * (r["r3"] + k3 * m3) / (r["t3"] + k3)
        al = r["tl"] * (r["rl"] + kl * ml) / (r["tl"] + kl)
        reali = 2 * r["r2"] + 3 * r["r3"] + r["rl"]
        out[t] = (2 * a2 + 3 * a3 + al - reali) / max(1, r["g"])
    return out


def talento(giocatori, squadre):
    """Valutazione dei tre migliori, pesata per presenze; in deviazioni standard."""
    gmax = {}
    for g in giocatori:
        gmax[g["squadra"]] = max(gmax.get(g["squadra"], 1), g["presenze"])
    v = {}
    for t in squadre:
        q = sorted((g["valutazione"] * g["presenze"] / gmax[t]
                    for g in giocatori if g["squadra"] == t), reverse=True)[:3]
        v[t] = sum(q + [8.0] * (3 - len(q)))
    a = np.array(list(v.values()))
    sd = a.std() or 1.0
    return {t: float((x - a.mean()) / sd) for t, x in v.items()}


def prepara(partite, stat, oggi):
    f = stima_forze(partite, oggi)
    zero = {t: 0.0 for t in f["att"]}
    # In difesa le percentuali da 3 e ai liberi dipendono molto dal caso.
    f["tiro_att"] = correzione_tiro(stat["attacco"], 300, 300, 100) if stat else zero
    f["tiro_dif"] = correzione_tiro(stat["difesa"], 300, 900, 2000) if stat else zero
    f["tal"] = talento(stat["giocatori"], list(f["att"])) if stat else zero
    return f


def pronostica(f, casa, ospite):
    def g(d, t):
        return d.get(t, 0.0)
    pc = f["media"] + f["campo"] / 2 + g(f["att"], casa) - g(f["dif"], ospite)
    po = f["media"] - f["campo"] / 2 + g(f["att"], ospite) - g(f["dif"], casa)
    pc += PESO_TIRO * (g(f["tiro_att"], casa) + g(f["tiro_dif"], ospite))
    po += PESO_TIRO * (g(f["tiro_att"], ospite) + g(f["tiro_dif"], casa))
    d = PESO_GIOCATORI * (g(f["tal"], casa) - g(f["tal"], ospite))
    d = max(-MAX_GIOCATORI, min(MAX_GIOCATORI, d))
    return pc + d / 2, po - d / 2


def punteggio(pc, po):
    """Arrotonda a un risultato valido: nel basket non esiste il pareggio."""
    a, b = round(pc), round(po)
    if a == b:
        if pc >= po:
            a += 1
        else:
            b += 1
    return a, b


def classifica(partite, penalizzazioni):
    c = {}
    for p in giocate(partite):
        for t, f, s in ((p["casa"], p["pc"], p["po"]), (p["ospite"], p["po"], p["pc"])):
            r = c.setdefault(t, {"id": t, "punti": -penalizzazioni.get(t, 0),
                                 "g": 0, "v": 0, "p": 0, "fatti": 0, "subiti": 0})
            r["g"] += 1; r["fatti"] += f; r["subiti"] += s
            if f > s:
                r["v"] += 1; r["punti"] += 2
            else:
                r["p"] += 1
    return sorted(c.values(), key=lambda r: (-r["punti"], -(r["fatti"] - r["subiti"])))
