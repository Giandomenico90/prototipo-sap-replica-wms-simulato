#!/usr/bin/env python3
"""Prototipo locale e simulato di integrazione SAP -> WMS.

Nessun dato reale, nessuna connessione esterna, nessuna AI.
Usa solo la libreria standard di Python.
"""
from __future__ import annotations

import html
import json
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "orders.json"
DB_FILE = BASE_DIR / "replica_simulato.db"


def load_orders() -> list[dict]:
    with DATA_FILE.open(encoding="utf-8") as f:
        return json.load(f)["orders"]


def order_issues(order: dict) -> list[str]:
    """Solo gli stati non rilasciati bloccano. Mancanze e ubicazioni sono avvisi operativi."""
    if order["status"] != "Rilasciato":
        return [f"Stato non rilasciato: {order['status']}"]
    return []


def order_warnings(order: dict) -> list[str]:
    warnings: list[str] = []
    for line in order["lines"]:
        if not line.get("location"):
            warnings.append(f"Riga {line['line']}: ubicazione da verificare")
        if line["stock"] < line["quantity"]:
            warnings.append(
                f"Riga {line['line']}: mancanti {line['quantity'] - line['stock']} "
                f"({line['stock']} disponibili su {line['quantity']} richiesti) - lista MANCANTI"
            )
    return warnings


def split_lines(order: dict) -> tuple[list[dict], list[dict]]:
    """Divide ogni riga in quantità prelevabile subito e quantità mancante."""
    available, missing = [], []
    for line in order["lines"]:
        available_qty = min(line["quantity"], max(line["stock"], 0))
        missing_qty = line["quantity"] - available_qty
        if available_qty:
            available.append({**line, "quantity": available_qty})
        if missing_qty:
            missing.append({**line, "quantity": missing_qty})
    return available, missing


def select_orders(orders: list[dict], requested_date: str, warehouse: str = "MAG01") -> list[dict]:
    selected = []
    for order in orders:
        if order["requested_date"] == requested_date and order["warehouse"] == warehouse:
            item = dict(order)
            item["issues"] = order_issues(order)
            item["warnings"] = order_warnings(order)
            item["ready"] = not item["issues"]
            item["available_lines"], item["missing_lines"] = split_lines(order)
            selected.append(item)
    return selected


def init_db() -> None:
    with sqlite3.connect(DB_FILE) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS replica_missions (
                order_id TEXT PRIMARY KEY,
                batch_id TEXT NOT NULL,
                requested_date TEXT NOT NULL,
                warehouse TEXT NOT NULL,
                customer TEXT NOT NULL,
                created_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT NOT NULL
            );
            """
        )


def transferred_ids() -> set[str]:
    init_db()
    with sqlite3.connect(DB_FILE) as conn:
        return {row[0] for row in conn.execute("SELECT order_id FROM replica_missions")}


def transfer_orders(order_ids: list[str], requested_date: str, warehouse: str = "MAG01") -> dict:
    """Trasferisce solo ordini pronti. Idempotente: un ordine non viene duplicato."""
    init_db()
    selected = {o["order_id"]: o for o in select_orders(load_orders(), requested_date, warehouse)}
    batch_id = datetime.now(timezone.utc).strftime("BATCH-%Y%m%d%H%M%S")
    created, skipped = [], []
    with sqlite3.connect(DB_FILE) as conn:
        for order_id in order_ids:
            order = selected.get(order_id)
            if order is None:
                skipped.append({"order_id": order_id, "reason": "Non presente nella selezione"})
                continue
            if not order["ready"]:
                skipped.append({"order_id": order_id, "reason": "; ".join(order["issues"])})
                continue
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO replica_missions
                (order_id, batch_id, requested_date, warehouse, customer, created_at, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    batch_id,
                    requested_date,
                    warehouse,
                    order["customer"],
                    datetime.now(timezone.utc).isoformat(),
                    json.dumps(order, ensure_ascii=False),
                ),
            )
            if cur.rowcount:
                created.append(order_id)
            else:
                skipped.append({"order_id": order_id, "reason": "Già trasferito: duplicato evitato"})
        conn.execute(
            "INSERT INTO audit_log(created_at, action, details) VALUES (?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(),
                "TRANSFER",
                json.dumps({"batch_id": batch_id, "created": created, "skipped": skipped}, ensure_ascii=False),
            ),
        )
    return {"batch_id": batch_id, "created": created, "skipped": skipped}


def missions_for_batch(batch_id: str) -> list[dict]:
    init_db()
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            "SELECT payload_json FROM replica_missions WHERE batch_id=? ORDER BY order_id", (batch_id,)
        ).fetchall()
    return [json.loads(row[0]) for row in rows]


def reset_demo() -> None:
    init_db()
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("DELETE FROM replica_missions")
        conn.execute("DELETE FROM audit_log")


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def page(title: str, body: str) -> bytes:
    return f"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:1100px;margin:32px auto;padding:0 18px;color:#17202a;background:#f6f7f9}}
.card{{background:white;border:1px solid #d9dee6;border-radius:14px;padding:20px;margin:18px 0}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:9px;border-bottom:1px solid #e5e8ee;text-align:left;vertical-align:top}}
button,input,select{{font:inherit;padding:9px 12px;border-radius:8px}}button{{cursor:pointer;border:0;background:#14532d;color:white}}
button.secondary{{background:#475569}}button.danger{{background:#991b1b}}.ok{{color:#166534;font-weight:700}}.bad{{color:#991b1b;font-weight:700}}
.badge{{display:inline-block;padding:2px 8px;border-radius:999px;background:#e2e8f0}}small{{color:#64748b}}.dot{{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px}}.dot.green{{background:#16a34a}}.dot.red{{background:#dc2626}}
@media print{{button,form,.no-print{{display:none}}body{{background:white;margin:0}}.card{{border:0}}}}
</style></head><body>{body}</body></html>""".encode()


def render_home(requested_date: str = "2026-12-14", warehouse: str = "MAG01", message: str = "") -> bytes:
    orders = select_orders(load_orders(), requested_date, warehouse)
    done = transferred_ids()
    rows = []
    for order in orders:
        already = order["order_id"] in done
        status = "Già in Replica" if already else ("Pronto con lista MANCANTI" if order["missing_lines"] else "Pronto") if order["ready"] else "Bloccato dai controlli"
        css = "ok" if order["ready"] and not already else "bad"
        lines = "<br>".join(
            f"<span class='dot {'green' if l['stock'] >= l['quantity'] else 'red'}' title='{'Disponibile' if l['stock'] >= l['quantity'] else 'Non disponibile / mancante'}'></span>{esc(l['material'])} · {esc(l['description'])} · {l['quantity']} {esc(l['unit'])} · ubicazione {esc(l['location'] or '—')}"
            for l in order["lines"]
        )
        issues = "<br>".join(esc(i) for i in order["issues"] + order["warnings"]) or "Nessuna anomalia"
        checkbox = "" if already or not order["ready"] else f'<input type="checkbox" name="order_id" value="{esc(order["order_id"])}" checked>'
        rows.append(
            f"<tr><td>{checkbox}</td><td><strong>{esc(order['order_id'])}</strong><br><small>{esc(order['order_type'])}</small></td>"
            f"<td>{esc(order['customer'])}<br><span class='badge'>{esc(order['priority'])}</span></td><td>{lines}</td>"
            f"<td class='{css}'>{esc(status)}<br><small>{issues}</small></td></tr>"
        )
    body = f"""
    <h1>Prototipo SAP → Replica simulato</h1>
    <p>Dati inventati, esecuzione locale, nessuna AI e nessuna connessione a sistemi aziendali.</p>
    {f'<div class="card">{esc(message)}</div>' if message else ''}
    <div class="card"><h2>Automazione a un click</h2>
    <p>Scegli la data: il sistema flagga in SAP simulato tutti i clienti/ordini da evadere, li passa a Replica simulato, separa lista di prelievo e MANCANTI e apre la stampa.</p>
    <form method="post" action="/one-click">
      <label>Data richiesta <input type="date" name="date" value="{esc(requested_date)}"></label>
      <label>Magazzino <select name="warehouse">
        <option {'selected' if warehouse=='MAG01' else ''}>MAG01</option>
        <option {'selected' if warehouse=='MAG02' else ''}>MAG02</option>
      </select></label>
      <button type="submit">Evadi, trasferisci e stampa</button>
    </form>
    <form method="get" style="margin-top:12px">
      <input type="hidden" name="date" value="{esc(requested_date)}">
      <input type="hidden" name="warehouse" value="{esc(warehouse)}">
      <button class="secondary" type="submit">Mostra anteprima manuale</button>
    </form></div>
    <div class="card"><h2>Anteprima ordini del {esc(requested_date)}</h2>
    <form method="post" action="/transfer">
      <input type="hidden" name="date" value="{esc(requested_date)}">
      <input type="hidden" name="warehouse" value="{esc(warehouse)}">
      <table><thead><tr><th></th><th>Ordine</th><th>Destinatario</th><th>Righe</th><th>Controlli</th></tr></thead>
      <tbody>{''.join(rows) or '<tr><td colspan="5">Nessun ordine trovato.</td></tr>'}</tbody></table>
      <p><button type="submit">Conferma e trasferisci a Replica simulato</button></p>
    </form></div>
    <form method="post" action="/reset"><button class="danger" type="submit">Azzera demo</button></form>
    """
    return page("Prototipo SAP Replica", body)


def render_picking(batch_id: str, result: dict | None = None, auto_print: bool = False) -> bytes:
    missions = missions_for_batch(batch_id)
    sections = []
    for order in missions:
        def rows(items):
            return "".join(
                f"<tr><td>{esc(l['location'] or 'Da verificare')}</td><td>{esc(l['material'])}</td><td>{esc(l['description'])}</td>"
                f"<td>{l['quantity']} {esc(l['unit'])}</td><td>☐</td></tr>"
                for l in items
            )
        available = order.get("available_lines", order["lines"])
        missing = order.get("missing_lines", [])
        sections.append(
            f"<div class='card'><h2>Lista di prelievo {esc(order['order_id'])}</h2>"
            f"<p>Destinatario: <strong>{esc(order['customer'])}</strong> · Data: {esc(order['requested_date'])} · Magazzino: {esc(order['warehouse'])}</p>"
            f"<p>Comporre la pedana con la merce disponibile.</p>"
            f"<table><thead><tr><th>Ubicazione</th><th>Materiale</th><th>Descrizione</th><th>Quantità</th><th>Prelevato</th></tr></thead><tbody>{rows(available) or '<tr><td colspan=5>Nessuna quantità disponibile subito.</td></tr>'}</tbody></table></div>"
        )
        if missing:
            sections.append(
                f"<div class='card'><h2>MANCANTI {esc(order['order_id'])}</h2>"
                f"<p>Articoli in attesa di produzione/carico. Dopo il carico, scansionare il barcode di questa lista sul terminale per vedere la giacenza e prelevare.</p>"
                f"<table><thead><tr><th>Ubicazione</th><th>Materiale</th><th>Descrizione</th><th>Quantità mancante</th><th>Prelevato</th></tr></thead><tbody>{rows(missing)}</tbody></table></div>"
            )
    skipped = ""
    if result and result["skipped"]:
        skipped = "<div class='card no-print'><h2>Ordini non trasferiti</h2><ul>" + "".join(
            f"<li>{esc(s['order_id'])}: {esc(s['reason'])}</li>" for s in result["skipped"]
        ) + "</ul></div>"
    body = f"""
    <h1>Liste di picking generate</h1><p>Batch: <strong>{esc(batch_id)}</strong></p>
    {skipped}{''.join(sections) or '<div class="card">Nessuna nuova missione creata.</div>'}
    {'<script>window.addEventListener("load", () => setTimeout(() => window.print(), 300));</script>' if auto_print else ''}
    <p class="no-print"><button onclick="window.print()">Stampa liste</button>
    <a href="/"><button class="secondary" type="button">Torna alla selezione</button></a></p>
    """
    return page("Liste di picking", body)


class Handler(BaseHTTPRequestHandler):
    def send_html(self, content: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        if parsed.path == "/":
            self.send_html(render_home(qs.get("date", ["2026-12-14"])[0], qs.get("warehouse", ["MAG01"])[0]))
        elif parsed.path == "/picking":
            self.send_html(render_picking(qs.get("batch", [""])[0]))
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        form = parse_qs(self.rfile.read(length).decode("utf-8"))
        if self.path == "/one-click":
            requested_date = form.get("date", [""])[0]
            warehouse = form.get("warehouse", ["MAG01"])[0]
            order_ids = [o["order_id"] for o in select_orders(load_orders(), requested_date, warehouse) if o["ready"]]
            result = transfer_orders(order_ids, requested_date, warehouse)
            self.send_html(render_picking(result["batch_id"], result, auto_print=True))
        elif self.path == "/transfer":
            result = transfer_orders(form.get("order_id", []), form.get("date", [""])[0], form.get("warehouse", ["MAG01"])[0])
            self.send_html(render_picking(result["batch_id"], result))
        elif self.path == "/reset":
            reset_demo()
            self.send_html(render_home(message="Demo azzerata."))
        else:
            self.send_error(404)

    def log_message(self, format, *args) -> None:
        return


if __name__ == "__main__":
    init_db()
    print("Prototipo disponibile su http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
