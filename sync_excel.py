#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script di sincronizzazione automatica da Excel all'applicazione Watergarden
Legge: uploads/Documenti/Estratti Banche/Estratti bancari.xlsx
Aggiorna:
 - records_data.json
 - data.js
 - banca_app.js
 - contabilita_app.js
 - banca.html / index.html (valori visualizzati)
"""

import os
import re
import json
import openpyxl
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "uploads", "Documenti", "Estratti Banche", "Estratti bancari.xlsx")

def sync_data():
    if not os.path.exists(EXCEL_PATH):
        print(f"[ERRORE] File non trovato: {EXCEL_PATH}")
        return False

    print(f"[INFO] Apertura del file Excel: {EXCEL_PATH}")
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    print(f"[INFO] Fogli disponibili: {wb.sheetnames}")

    # 1. Carica records_data.json esistente
    records_file = os.path.join(BASE_DIR, "records_data.json")
    with open(records_file, 'r', encoding='utf-8') as f:
        existing_records = json.load(f)

    # 2. Parsing foglio Olkypro Watergarden
    ws_olky = wb['Olkypro Watergarden']
    olky_records = []
    current_olky_bal = 0.0

    for r in range(2, ws_olky.max_row + 1):
        nr = ws_olky.cell(r, 2).value
        dt = ws_olky.cell(r, 3).value
        valuta = ws_olky.cell(r, 4).value
        desc = ws_olky.cell(r, 5).value
        cat = ws_olky.cell(r, 6).value
        imp = ws_olky.cell(r, 7).value
        saldo = ws_olky.cell(r, 8).value

        # Ignora righe prive di data o con importo/saldo non numerico se desc è vuoto
        if nr is None and dt is None and desc is None:
            if isinstance(saldo, (int, float)):
                current_olky_bal = float(saldo)
            continue

        if not isinstance(nr, (int, float)):
            if isinstance(saldo, (int, float)):
                current_olky_bal = float(saldo)
            continue

        nr_int = int(nr)
        dt_str = dt.strftime('%Y-%m-%d') if hasattr(dt, 'strftime') else str(dt or '')
        val_str = valuta.strftime('%Y-%m-%d') if hasattr(valuta, 'strftime') else str(valuta or dt_str)
        desc_str = str(desc or '').strip()
        amt = float(imp) if isinstance(imp, (int, float)) else 0.0
        bal = float(saldo) if isinstance(saldo, (int, float)) else current_olky_bal

        # Determina pcn_code e categoria
        pcn = "513"
        category = str(cat or '').strip()
        party = "Olky Payment Services S.A."

        if "Essedi" in desc_str:
            pcn = "61348"
            category = "Services Comptables & Domiciliation"
            party = "Essedi Partners SA"
        elif "Kleyr" in desc_str or "Grasso" in desc_str:
            pcn = "613483"
            category = "Honoraires Juridiques"
            party = "Kleyr Grasso Avocats"
        elif "Cotisation" in desc_str or "Chambre" in desc_str:
            pcn = "6138"
            category = "Cotisations"
            party = "Chambre de Commerce / RCS"
        elif "Impôt" in desc_str or "Imposte" in desc_str or "Fortune" in desc_str:
            pcn = "682"
            category = "Impôts & Taxes"
            party = "Administration des Contributions Directes"
        elif "Spese" in desc_str or "Frais" in desc_str or "Account" in desc_str:
            pcn = "61333"
            category = "Frais Bancaires"
            party = "Olky Payment Services S.A."
        elif not category:
            category = "Opération Bancaire"

        rec = {
            "id": f"TX-OLKY-{nr_int:03d}",
            "nr": nr_int,
            "date": dt_str,
            "date_valeur": val_str,
            "bank": "olky",
            "pcn_code": pcn,
            "category": category,
            "description": desc_str,
            "party": party,
            "amount": amt,
            "balance": round(bal, 2),
            "type": "credit" if amt >= 0 else "debit",
            "reference": f"OLKY-2026-{nr_int:03d}"
        }
        olky_records.append(rec)
        current_olky_bal = bal

    # 3. Parsing foglio Revolut
    ws_rev = wb['Revolut']
    rev_records = []
    current_rev_bal = 0.0

    for r in range(2, ws_rev.max_row + 1):
        nr = ws_rev.cell(r, 2).value
        dt = ws_rev.cell(r, 3).value
        valuta = ws_rev.cell(r, 4).value
        desc = ws_rev.cell(r, 5).value
        cat = ws_rev.cell(r, 6).value
        imp = ws_rev.cell(r, 7).value
        saldo = ws_rev.cell(r, 8).value

        if nr is None and dt is None:
            if isinstance(saldo, (int, float)):
                current_rev_bal = float(saldo)
            continue

        if not isinstance(nr, (int, float)):
            if isinstance(saldo, (int, float)):
                current_rev_bal = float(saldo)
            continue

        nr_int = int(nr)
        dt_str = dt.strftime('%Y-%m-%d') if hasattr(dt, 'strftime') else str(dt or '')
        val_str = valuta.strftime('%Y-%m-%d') if hasattr(valuta, 'strftime') else str(valuta or dt_str)
        desc_str = str(desc or '').strip()
        amt = float(imp) if isinstance(imp, (int, float)) else 0.0
        bal = float(saldo) if isinstance(saldo, (int, float)) else current_rev_bal

        pcn = "61333" if "Spese" in desc_str or "Account" in desc_str else "513"
        category = str(cat or 'Frais Bancaires').strip()
        party = "Revolut Bank UAB"
        if "Finanziamento" in desc_str:
            pcn = "422"
            category = "Apport de Trésorerie"
            party = "Franco Toscano"

        rec = {
            "id": f"TX-REV-{nr_int:03d}",
            "nr": nr_int,
            "date": dt_str,
            "date_valeur": val_str,
            "bank": "revolut",
            "pcn_code": pcn,
            "category": category,
            "description": desc_str,
            "party": party,
            "amount": amt,
            "balance": round(bal, 2),
            "type": "credit" if amt >= 0 else "debit",
            "reference": f"REV-2026-{nr_int:03d}"
        }
        rev_records.append(rec)
        current_rev_bal = bal

    # Unisci tutti i records ordinati per data / banca
    all_new_records = olky_records + rev_records
    all_new_records.sort(key=lambda x: (x['date'], x['id']))

    print(f"[OK] Olky records: {len(olky_records)}, ultimo saldo Olky: {current_olky_bal:.2f} €")
    print(f"[OK] Revolut records: {len(rev_records)}, ultimo saldo Revolut: {current_rev_bal:.2f} €")
    total_treasury = current_olky_bal + current_rev_bal
    print(f"[OK] Liquidità Totale: {total_treasury:.2f} €")

    # Salva records_data.json
    with open(records_file, 'w', encoding='utf-8') as f:
        json.dump(all_new_records, f, indent=4, ensure_ascii=False)
    print(f"[OK] Salvato {records_file} ({len(all_new_records)} scritture)")

    # 4. Aggiorna data.js
    data_js_path = os.path.join(BASE_DIR, "data.js")
    with open(data_js_path, 'r', encoding='utf-8') as f:
        data_text = f.read()

    # Sostituisci records in data.js
    json_records_str = json.dumps(all_new_records, indent=4, ensure_ascii=False)
    # Rimpiazza la sezione "records": [ ... ]
    data_text = re.sub(r'"records":\s*\[[\s\S]*?\n\s*\]\s*(,?\s*\n\s*\})',
                       f'"records": {json_records_str}\\1', data_text)

    # Aggiorna i saldi bancari di olky in data.js
    data_text = re.sub(r'("balance_current":\s*)[0-9.]+', f'\\g<1>{current_olky_bal:.2f}', data_text, count=1)
    data_text = re.sub(r'("balance":\s*)[0-9.]+', f'\\g<1>{current_olky_bal:.2f}', data_text, count=1)

    with open(data_js_path, 'w', encoding='utf-8') as f:
        f.write(data_text)
    print(f"[OK] Aggiornato {data_js_path}")

    # 5. Aggiorna contabilita_app.js
    contab_path = os.path.join(BASE_DIR, "contabilita_app.js")
    with open(contab_path, 'r', encoding='utf-8') as f:
        contab_text = f.read()

    # Aggiorna conto 5131000
    contab_text = re.sub(
        r'(\{\s*ref:\s*"5131000"[^\}]*val_2026:\s*)[0-9.]+',
        f'\\g<1>{current_olky_bal:.2f}',
        contab_text
    )
    # Aggiorna sintesi bal-5131000
    contab_text = re.sub(
        r'(\{\s*id:\s*"bal-5131000"[^\}]*val_2026:\s*)[0-9.]+',
        f'\\g<1>{total_treasury:.2f}',
        contab_text
    )

    # Aggiorna le spese Essedi Partners 2026 in contabilita_app.js se presenti
    # Fattura 2026-149: Domiciliazione = 368.78, Bureau = 325.75
    contab_text = re.sub(
        r'(\{\s*ref:\s*"613482"[^\}]*val_2026:\s*)[0-9.]+',
        r'\g<1>368.78',
        contab_text
    )
    contab_text = re.sub(
        r'(\{\s*ref:\s*"613481"[^\}]*val_2026:\s*)[0-9.]+',
        r'\g<1>325.75',
        contab_text
    )

    with open(contab_path, 'w', encoding='utf-8') as f:
        f.write(contab_text)
    print(f"[OK] Aggiornato {contab_path}")

    # 6. Aggiorna banca_app.js per rendere dinamico il recupero dei saldi da WATERGARDEN_DATA
    banca_js_path = os.path.join(BASE_DIR, "banca_app.js")
    with open(banca_js_path, 'r', encoding='utf-8') as f:
        b_text = f.read()
    b_text = re.sub(
        r'const olkyBal = [0-9.]+;',
        f'const olkyBal = window.WATERGARDEN_DATA?.bank_accounts?.olky?.balance ?? {current_olky_bal:.2f};',
        b_text
    )
    b_text = re.sub(
        r'const revBal = [0-9.]+;',
        f'const revBal = window.WATERGARDEN_DATA?.bank_accounts?.revolut?.balance ?? {current_rev_bal:.2f};',
        b_text
    )
    with open(banca_js_path, 'w', encoding='utf-8') as f:
        f.write(b_text)
    print(f"[OK] Aggiornato {banca_js_path}")

    # 7. Aggiorna HTML statici banca.html e index.html per evitare flash di vecchi valori
    def format_it(val):
        parts = f"{val:.2f}".split('.')
        parts[0] = re.sub(r'\B(?=(\d{3})+(?!\d))', '.', parts[0])
        return f"{parts[0]},{parts[1]} €"

    olky_fmt = format_it(current_olky_bal)
    tot_fmt = format_it(total_treasury)

    banca_html_path = os.path.join(BASE_DIR, "banca.html")
    with open(banca_html_path, 'r', encoding='utf-8') as f:
        bh = f.read()
    bh = re.sub(r'(id="olky-balance-display"[^>]*>)[^<]+<', f'\\g<1>{olky_fmt}<', bh)
    bh = re.sub(r'(id="global-treasury-display"[^>]*>)[^<]+<', f'\\g<1>{tot_fmt}<', bh)
    with open(banca_html_path, 'w', encoding='utf-8') as f:
        f.write(bh)
    print(f"[OK] Aggiornato {banca_html_path}")

    index_html_path = os.path.join(BASE_DIR, "index.html")
    with open(index_html_path, 'r', encoding='utf-8') as f:
        ih = f.read()
    ih = re.sub(r'11\.440,97\s*€', olky_fmt, ih)
    ih = re.sub(r'12\.093,22\s*€', tot_fmt, ih)
    with open(index_html_path, 'w', encoding='utf-8') as f:
        f.write(ih)
    print(f"[OK] Aggiornato {index_html_path}")

    print("\n[SUCCESSO] Tutti i dati dell'applicazione Watergarden sono stati sincronizzati con successo dall'Excel!")
    return True

if __name__ == '__main__':
    sync_data()
