#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script di sincronizzazione automatica da Excel all'applicazione Watergarden
Legge: uploads/Documenti/Estratti Banche/Estratti bancari.xlsx
Aggiorna in modo sicuro e senza toccare i soci (partners) o bilanci storici:
 - records_data.json
 - data.js (solo i movimenti bancari e i saldi conti)
 - banca_app.js
 - contabilita_app.js
 - banca.html / index.html
"""

import os
import re
import json
import glob
from datetime import datetime
import openpyxl

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "uploads", "Documenti", "Estratti Banche", "Estratti bancari.xlsx")

def sync_data():
    if not os.path.exists(EXCEL_PATH):
        print(f"[ERRORE] File non trovato: {EXCEL_PATH}")
        return False

    print(f"[INFO] Apertura del file Excel: {EXCEL_PATH}")
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)

    # 1. Parsing foglio Olkypro Watergarden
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

    # 2. Parsing foglio Revolut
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

    # Unisci tutti i records ordinati
    all_new_records = olky_records + rev_records
    all_new_records.sort(key=lambda x: (x['date'], x['id']))

    total_treasury = current_olky_bal + current_rev_bal
    print(f"[OK] Olky saldo: {current_olky_bal:.2f} €, Revolut saldo: {current_rev_bal:.2f} €, Totale: {total_treasury:.2f} €")

    # Salva records_data.json
    records_file = os.path.join(BASE_DIR, "records_data.json")
    with open(records_file, 'w', encoding='utf-8') as f:
        json.dump(all_new_records, f, indent=4, ensure_ascii=False)
    print(f"[OK] Salvato {records_file}")

    # Aggiorna data.js in modo CHIRURGICO:
    # 1. Aggiorna bank_accounts
    data_js_path = os.path.join(BASE_DIR, "data.js")
    with open(data_js_path, 'r', encoding='utf-8') as f:
        data_text = f.read()

    # Rimpiazzo sicuro dei saldi olky
    data_text = re.sub(
        r'("olky":\s*\{[^}]*?"balance_current":\s*)[0-9.]+',
        f'\\g<1>{current_olky_bal:.2f}',
        data_text
    )
    data_text = re.sub(
        r'("olky":\s*\{[^}]*?"balance":\s*)[0-9.]+',
        f'\\g<1>{current_olky_bal:.2f}',
        data_text
    )

    # Rimpiazzo sicuro dei soli record tra '"records": [' e la chiusura '],' prima di '"accounting_by_year"'
    records_idx = data_text.find('"records": [')
    acc_idx = data_text.find('"accounting_by_year"')
    if records_idx != -1 and acc_idx != -1:
        # Trova la fine di records prima di acc_idx
        closing_bracket = data_text.rfind('],', records_idx, acc_idx)
        if closing_bracket != -1:
            json_records = json.dumps(all_new_records, indent=8, ensure_ascii=False)
            # Indent standard per data.js
            data_text = data_text[:records_idx] + f'"records": {json_records}' + data_text[closing_bracket + 1:]

    now_str = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    now_date_short = datetime.now().strftime("%d/%m/%Y")

    # Aggiorna updated_at in data.js
    data_text = re.sub(
        r'("updated_at":\s*")[^"]+(")',
        f'\\g<1>{now_str}\\g<2>',
        data_text
    )

    with open(data_js_path, 'w', encoding='utf-8') as f:
        f.write(data_text)
    print(f"[OK] Aggiornato {data_js_path} (updated_at: {now_str})")

    # Aggiorna anche i file HTML statici per #sidebar-updated-at
    for h_file in glob.glob(os.path.join(BASE_DIR, "*.html")):
        try:
            with open(h_file, 'r', encoding='utf-8') as hf:
                hc = hf.read()
            if 'sidebar-updated-at' in hc:
                hc = re.sub(
                    r'(id="sidebar-updated-at"[^>]*>)[^<]+<',
                    f'\\g<1>{now_date_short}<',
                    hc
                )
                with open(h_file, 'w', encoding='utf-8') as hf:
                    hf.write(hc)
        except Exception:
            pass

    # Aggiorna contabilita_app.js
    contab_path = os.path.join(BASE_DIR, "contabilita_app.js")
    with open(contab_path, 'r', encoding='utf-8') as f:
        contab_text = f.read()

    contab_text = re.sub(
        r'(\{\s*ref:\s*"5131000"[^\}]*val_2026:\s*)[0-9.]+',
        f'\\g<1>{current_olky_bal:.2f}',
        contab_text
    )
    contab_text = re.sub(
        r'(\{\s*id:\s*"bal-5131000"[^\}]*val_2026:\s*)[0-9.]+',
        f'\\g<1>{total_treasury:.2f}',
        contab_text
    )
    with open(contab_path, 'w', encoding='utf-8') as f:
        f.write(contab_text)
    print(f"[OK] Aggiornato {contab_path}")

    # Aggiorna banca_app.js
    banca_js_path = os.path.join(BASE_DIR, "banca_app.js")
    with open(banca_js_path, 'r', encoding='utf-8') as f:
        b_text = f.read()
    b_text = re.sub(
        r'const olkyBal = [^;]+;',
        f'const olkyBal = window.WATERGARDEN_DATA?.bank_accounts?.olky?.balance ?? {current_olky_bal:.2f};',
        b_text
    )
    b_text = re.sub(
        r'const revBal = [^;]+;',
        f'const revBal = window.WATERGARDEN_DATA?.bank_accounts?.revolut?.balance ?? {current_rev_bal:.2f};',
        b_text
    )
    with open(banca_js_path, 'w', encoding='utf-8') as f:
        f.write(b_text)
    print(f"[OK] Aggiornato {banca_js_path}")

    print("\n[SUCCESSO] Sincronizzazione completata perfettamente!")
    return True

if __name__ == '__main__':
    sync_data()
