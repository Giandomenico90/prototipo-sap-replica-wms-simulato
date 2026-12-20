# Prototipo simulato SAP → Replica WMS

Progetto personale di apprendimento e portfolio che simula, con **dati interamente inventati**, il flusso operativo tra un ERP SAP e un WMS Replica: selezione degli ordini per data, trasferimento simulato, lista di prelievo, lista separata **Mancanti**, spunte su tablet, quantità parziali, presa in carico per operatore e storico delle attività completate.

## Ruolo e obiettivo

Ho definito i requisiti partendo dalla mia esperienza operativa in magazzino e logistica: movimenti merci, picking, packing, inventario, giacenze e gestione delle eccezioni quando la merce richiesta non è interamente disponibile. Lo sviluppo è stato assistito e fa parte del mio percorso di apprendimento tecnico; non presento il prototipo come un'integrazione aziendale già funzionante.

## Cosa simula

- ordini inventati selezionati per data e magazzino;
- articoli disponibili e non disponibili, senza bloccare l'intero ordine per giacenza insufficiente;
- separazione tra lista di prelievo e lista **Mancanti**;
- copia commissione su tablet con spunte e quantità parziali;
- sblocco simulato dei mancanti dopo il carico della produzione;
- presa in carico per operatore/tablet e blocco se un collega ha già preso lo stesso cliente;
- storico filtrabile delle commissioni completate;
- protezione dai duplicati e registro delle operazioni nella versione Python locale.

## Cosa non fa

- Non si collega a SAP o Replica reali.
- Non contiene dati aziendali, clienti reali, credenziali o documenti interni.
- Non automatizza sistemi di produzione.
- Un eventuale collegamento reale richiederebbe autorizzazione dell'azienda/IT e un'interfaccia ufficiale con permessi limitati, ambiente di test, audit e gestione degli errori.

## Come provarlo

### Versione tablet

Apri `index.html` nel browser.

### Versione Python locale

```bash
cd python
python3 app.py
```

Poi apri `http://127.0.0.1:8000`.

Su Windows, se necessario, usa `py app.py`.

## Struttura

- `index.html` — versione tablet/telefono con logica simulata.
- `python/app.py` — server locale Python con sola libreria standard.
- `python/data/orders.json` — ordini inventati usati dalla simulazione.
- `python/tests/test_app.py` — test della logica locale.
- `LEGGIMI.txt` — note sulle versioni incluse nel pacchetto originale.
