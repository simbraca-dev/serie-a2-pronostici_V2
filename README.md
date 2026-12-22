# Pronostico Serie A2

Una pagina con un solo pulsante: **Pronostico**. Mostra le partite del prossimo turno di Serie A2 con il risultato finale previsto.

I dati si aggiornano da soli due volte al giorno, quindi il turno nuovo compare entro la mattina dopo l'ultima partita. Non servono server, chiavi o abbonamenti.

## Pubblicare l'app

1. Su GitHub crea un repository nuovo e **Public** (le Pages gratuite richiedono un repository pubblico). Lascialo vuoto, senza README.
2. Estrai lo zip e carica **il contenuto** della cartella `pronostico-a2`, non la cartella stessa.

   Da terminale, dentro la cartella:

   ```
   git init -b main
   git add .
   git commit -m "Prima versione"
   git remote add origin https://github.com/UTENTE/REPOSITORY.git
   git push -u origin main
   ```

   Oppure dal sito: **uploading an existing file**, trascina tutto e premi **Commit changes**.
   La cartella `.github` è nascosta su Mac: nel Finder premi `Cmd + Shift + .` per vederla. Se non viene caricata, scegli **Add file > Create new file**, scrivi come nome `.github/workflows/aggiorna.yml` e incolla il contenuto di quel file.
3. Apri **Settings > Pages** e in **Source** scegli **GitHub Actions**.
4. Apri **Actions > Aggiorna pronostici > Run workflow**.

Quando compare la spunta verde, l'indirizzo del sito è in **Settings > Pages**, di solito `https://UTENTE.github.io/REPOSITORY/`.

Il primo avvio parte da solo al caricamento e può risultare fallito (X rossa), perché il passo 3 non è ancora stato fatto. È normale: basta il passo 4.

## Come nasce il pronostico

| Dati | Uso |
|---|---|
| Risultati di tutte le giornate | Forza in attacco e in difesa di ogni squadra, corretta per avversari affrontati e fattore campo. Le partite recenti pesano di più. |
| Statistiche offensive e difensive | Correggono i punti dovuti a percentuali al tiro insolitamente alte o basse. |
| Statistiche individuali | Piccolo peso alla valutazione dei tre migliori giocatori di ogni squadra. |

La classifica è ricalcolata dai risultati e salvata in `data/classifica.json`. È un controllo sui dati: non entra nel pronostico, perché i risultati contengono già la stessa informazione.

**Affidabilità.** Provando il calcolo basato sui risultati sulle giornate dalla 6ª alla 16ª, con i soli dati precedenti a ogni partita, il vincente è giusto in 76 partite su 110 (69%). Puntando sempre sulla squadra di casa sarebbe il 61%. L'errore medio sullo scarto è di 8,6 punti. Le correzioni per tiro e giocatori non sono comprese nella prova, perché il sito pubblica solo i totali di oggi e non quelli del passato. I parametri sono stati scelti sulle stesse partite, quindi il dato reale può essere un po' più basso.

Il modello non conosce infortuni, squalifiche e nuovi acquisti.

Per ripetere la prova: `python scripts/verifica.py`.

## Manutenzione

- **Penalizzazioni:** in `config.json`, voce `penalizzazioni` (ora Mestre, 2 punti). Tocca solo la classifica.
- **Nuova stagione:** in `config.json` cambia `stagione` (`x2627` diventa `x2728`), `id_statistiche` (il numero nell'indirizzo delle statistiche LNP), `giornate` e `penalizzazioni`. Poi cancella i file dentro `data`.
- **X rossa in Actions:** il sito resta online con gli ultimi pronostici. Apri l'esecuzione per leggere l'errore. Se il sito LNP non rispondeva, il giro successivo sistema tutto.
- **Avviso "Statistiche non aggiornate":** risultati e calendario sono aggiornati, le statistiche sono le ultime salvate.
- **Aggiornamenti fermi:** GitHub sospende gli avvii automatici dopo 60 giorni senza modifiche, per esempio d'estate. Si riattivano dalla scheda **Actions**.

## Provarla sul computer

```
pip install -r requirements.txt
python scripts/aggiorna.py
```

Poi apri `site/index.html`.

## Fonti

Dati di [Lega Nazionale Pallacanestro](https://www.legapallacanestro.com/serie-a2). Progetto non ufficiale.
