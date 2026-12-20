# Prototipo locale SAP → WMS simulato

Prototipo didattico e da portfolio che simula un'automazione interna:

1. selezione degli ordini da un SAP simulato in base a data e magazzino;
2. anteprima con controlli su stato e avvisi su ubicazione/giacenza;
3. conferma umana;
4. trasferimento a un Replica/WMS simulato salvato in SQLite;
5. generazione di lista di prelievo e lista separata MANCANTI stampabili;
6. prevenzione dei duplicati e registro di audit.

Non usa AI, servizi esterni o dati reali. Tutti gli ordini, clienti, materiali e magazzini sono inventati.

## Avvio

Requisito: Python 3.10 o successivo. Nessuna libreria esterna.

```bash
python3 app.py
```

Poi aprire nel browser:

```text
http://127.0.0.1:8000
```

Per fermare il programma premere `Ctrl+C` nel terminale.

## Prova guidata

1. Lasciare data `2026-12-14` e magazzino `MAG01`.
2. Premere **Seleziona da SAP simulato**.
3. Osservare che:
   - `SO-1001` è pronto;
   - `SO-1002` viene trasferito: 45 pezzi nella lista normale e 5 nella lista MANCANTI;
   - `PO-2001` segnala l'ubicazione da verificare.
4. Confermare il trasferimento.
5. Stampare lista di prelievo e lista MANCANTI dal browser. La pedana si compone con la merce disponibile; i mancanti si prelevano dopo produzione/carico scansionando la loro lista sul terminale.
6. Tornare indietro e riprovare: l'ordine già trasferito non viene duplicato.
7. Usare **Azzera demo** per ripartire.

## Test

```bash
python3 -m unittest discover -s tests -v
```

## Come diventerebbe un'integrazione aziendale vera

In azienda il file `data/orders.json` verrebbe sostituito da un'interfaccia SAP approvata, per esempio API/OData/RFC/IDoc secondo l'architettura esistente. Il database SQLite verrebbe sostituito dall'interfaccia ufficiale di importazione o dalle API del WMS. Servirebbero inoltre:

- autorizzazione di responsabile logistica e IT;
- ambiente di test separato dalla produzione;
- account di servizio con permessi minimi;
- gestione errori, retry controllati e riconciliazione;
- audit, backup e procedura di emergenza;
- formazione degli utenti e approvazione del processo.

Non collegare questo prototipo a SAP o Replica reali e non usare dati aziendali senza autorizzazione formale.

## Competenze dimostrate

- analisi di un processo logistico;
- Python e SQL/SQLite;
- validazione dati ed eccezioni;
- idempotenza e prevenzione duplicati;
- audit trail;
- interfaccia utente e stampa operativa;
- test automatici;
- progettazione di integrazione ERP-WMS con conferma umana.
