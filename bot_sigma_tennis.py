import requests
import json
import os
import uuid
import html
import statistics
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "chiave_default_sicurezza")
CHAT_ID = os.environ.get("CHAT_ID") or os.environ.get("OMEGA_CHAT_ID")

MAPPA_BOOKMAKER_ITALIA = {
    "unibet": "Unibet / Eurobet", "leovegas": "LeoVegas / Eurobet", "casumo": "Eurobet",
    "bwin": "Sisal / Bwin", "betsson": "Sisal / Betsson", "nordicbet": "Sisal / GoldBet",
    "williamhill": "William Hill", "888sport": "888sport", "betway": "Betway",
    "marathonbet": "Snai / Bet365", "pinnacle": "Bet365 / Snai", "coolbet": "GoldBet / PlanetWin365",
    "suprabets": "PlanetWin365", "everygame": "Snai", "betonlineag": "Bet365",
    "coral": "Eurobet", "ladbrokes": "Sisal", "paddypower": "Betfair Sport", "skybet": "SkyBet / Sisal"
}

def ottieni_pool_chiavi():
    nomi_secrets = [
        "CHIAVE_D", "CHIAVE_E", "CHIAVE_A", "CHIAVE_B", "CHIAVE_C",
        "ODDS_API_KEY", "API_KEY_ALPHA", "API_KEY_ARBITRO",
        "API_FOOTBALL_OMEGA_KEY", "API_FOOTBALL_KEY", "FOOTBALL_DATA_KEY"
    ]
    pool = []
    for nome in nomi_secrets:
        val = os.environ.get(nome, "")
        for k in val.split(","):
            k_clean = k.strip()
            if k_clean and k_clean not in pool:
                pool.append(k_clean)
    return pool

def esegui_richiesta_api(url_template):
    for chiave in ottieni_pool_chiavi():
        url = url_template.replace("API_KEY_SEGRETA", chiave)
        try:
            res = requests.get(url, timeout=12)
            if res.status_code == 200:
                return res.json()
        except:
            pass
    return None

def formatta_nome_bookmaker(key_book, title_book):
    k = key_book.lower()
    for chiave, nome_ita in MAPPA_BOOKMAKER_ITALIA.items():
        if chiave in k or chiave in title_book.lower():
            return nome_ita
    return title_book

def power_devig_2way(q1, q2):
    raw = [1.0 / q1, 1.0 / q2]
    somma = sum(raw)
    if somma <= 1.0:
        return raw[0] / somma, raw[1] / somma
    lo, hi = 1.0, 5.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if (raw[0] ** mid + raw[1] ** mid) > 1.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2.0
    p1, p2 = raw[0] ** k, raw[1] ** k
    tot = p1 + p2
    return p1 / tot, p2 / tot

def trova_tornei_tennis_attivi():
    dati = esegui_richiesta_api("https://api.the-odds-api.com/v4/sports/?apiKey=API_KEY_SEGRETA")
    if not dati:
        return []
    # Solo circuiti principali ATP e WTA (esclude esibizioni e tornei minori senza liquidità)
    tornei = [
        s['key'] for s in dati
        if s.get('active') and ('tennis_atp' in s.get('key', '').lower() or 'tennis_wta' in s.get('key', '').lower())
    ]
    # Priorità ai tornei ATP
    tornei.sort(key=lambda k: 0 if 'atp' in k.lower() else 1)
    return tornei[:6]

def carica_database_principale():
    if os.path.exists('database.json'):
        with open('database.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'capitale_iniziale': 200.0, 'schedine': []}

def salva_database_principale(db):
    with open('database.json', 'w', encoding='utf-8') as f:
        json.dump(db, f, indent=4, ensure_ascii=False)

def calcola_cassa_sigma(db):
    cassa = float(db.get('capitale_iniziale', 200.0))
    for s in db.get('schedine', []):
        if str(s.get('modello', '')).lower() == 'sigma' and s.get('stato_schedina') in ['vinta', 'persa']:
            imp = float(s.get('importo', 10.0))
            rit = float(s.get('ritorno_potenziale', 0.0))
            cassa += (rit - imp) if s['stato_schedina'] == 'vinta' else -imp
    return max(100.0, min(400.0, cassa))

def ottieni_partite_gia_giocate(db):
    id_giocati = set()
    match_giocati = set()
    for s in db.get('schedine', []):
        if str(s.get('modello', '')).lower() == 'sigma':
            for p in s.get('partite', []):
                if p.get('id_partita'):
                    id_giocati.add(str(p.get('id_partita')))
                c = str(p.get('squadra_casa', '')).lower().strip()
                t = str(p.get('squadra_trasferta', '')).lower().strip()
                if c and t:
                    match_giocati.add(f"{c} - {t}")
    return id_giocati, match_giocati

def esegui_sigma_tennis():
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    data_oggi_str = oggi.strftime("%d/%m/%Y")
    inizio_finestra = oggi + timedelta(minutes=20)
    limite_temporale = oggi + timedelta(hours=48)

    db_principale = carica_database_principale()

    if any(str(s.get('modello', '')).lower() == 'sigma' and s.get('data_creazione') == data_oggi_str for s in db_principale.get('schedine', [])):
        print(f"[SIGMA] Operazione del {data_oggi_str} già presente. Salto.")
        return

    id_gia_giocati, match_gia_giocati = ottieni_partite_gia_giocate(db_principale)
    tornei_attivi = trova_tornei_tennis_attivi()
    if not tornei_attivi:
        print("[SIGMA] Nessun torneo ATP/WTA attivo al momento.")
        return

    candidati_valore = []

    for torneo in tornei_attivi:
        is_wta = 'wta' in torneo.lower()
        url_template = f"https://api.the-odds-api.com/v4/sports/{torneo}/odds/?apiKey=API_KEY_SEGRETA&regions=eu,uk&markets=h2h"
        partite = esegui_richiesta_api(url_template)
        if not partite:
            continue

        for p in partite:
            data_ita = datetime.strptime(p['commence_time'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso_italia)
            if data_ita < inizio_finestra or data_ita > limite_temporale:
                continue

            g1 = p['home_team'].strip()
            g2 = p['away_team'].strip()
            match_key = f"{g1} - {g2}".lower()
            if str(p['id']) in id_gia_giocati or match_key in match_gia_giocati:
                continue

            pin_q = None
            quote_1, quote_2 = [], []
            offerte_1, offerte_2 = [], []

            for book in p.get('bookmakers', []):
                key_b = book.get('key', '').lower()
                title_b = book.get('title', '')
                if 'exchange' in title_b.lower() or 'betfair' in key_b or 'matchbook' in key_b:
                    continue
                for m in book.get('markets', []):
                    if m.get('key') == 'h2h':
                        q1, q2 = None, None
                        for out in m.get('outcomes', []):
                            if out['name'] == p['home_team']: q1 = out['price']
                            elif out['name'] == p['away_team']: q2 = out['price']
                        if q1 and q2:
                            if key_b == 'pinnacle':
                                pin_q = (q1, q2)
                            quote_1.append(q1); quote_2.append(q2)
                            nome_b = formatta_nome_bookmaker(key_b, title_b)
                            offerte_1.append((q1, nome_b))
                            offerte_2.append((q2, nome_b))

            fonte_sharp = False
            if pin_q:
                p1_pura, p2_pura = power_devig_2way(pin_q[0], pin_q[1])
                fonte_sharp = True
            elif len(quote_1) >= 4:
                p1_pura, p2_pura = power_devig_2way(statistics.median(quote_1), statistics.median(quote_2))
            else:
                continue

            # Controlla valore puro su entrambi i giocatori senza distorsioni Monte Carlo
            for nome_g, prob_r, offerte in [
                (g1, p1_pura, offerte_1),
                (g2, p2_pura, offerte_2)
            ]:
                if prob_r < 0.50:
                    continue
                q_fair = 1.0 / prob_r
                tetto = min(2.25, q_fair * 1.15)
                valide = [x for x in offerte if 1.42 <= x[0] <= tetto]
                if not valide:
                    continue
                valide.sort(key=lambda x: -x[0])
                quota_top, book_top = valide[0]

                ev = (prob_r * quota_top) - 1.0
                # WTA richiede margine di sicurezza più alto per la maggiore volatilità
                soglia_ev = (0.035 if is_wta else 0.020) + (0.0 if fonte_sharp else 0.010)
                if ev >= soglia_ev:
                    candidati_valore.append({
                        'id_partita': p['id'],
                        'data': data_ita.strftime("%d/%m %H:%M"),
                        'squadra_casa': g1,
                        'squadra_trasferta': g2,
                        'pronostico': f"Vittoria {nome_g}",
                        'quota': round(quota_top, 2),
                        'bookmaker': book_top,
                        'prob': prob_r,
                        'ev': round(ev, 4),
                        'is_wta': is_wta,
                        'lega': torneo,
                        'stato': 'in attesa',
                        'risultato_reale': ''
                    })

    if not candidati_valore:
        print("[SIGMA NO-BET] Nessun match ATP/WTA con +EV reale rispetto a Pinnacle. Cassa protetta!")
        return

    # Priorità ad ATP e miglior EV reale (SOLO SINGOLA)
    candidati_valore.sort(key=lambda x: (1 if x['is_wta'] else 0, -x['ev']))
    scelta = candidati_valore[0]

    cassa_sigma = calcola_cassa_sigma(db_principale)
    b = scelta['quota'] - 1.0
    kelly_puro = max(0.0, ((b * scelta['prob']) - (1.0 - scelta['prob'])) / b)
    # Stake conservativo: 2% - 4% della cassa reale Sigma
    stake_kelly = round(cassa_sigma * max(0.02, min(0.04, kelly_puro * 0.25)), 1)
    quota_totale = scelta['quota']

    partita_db = [{k: v for k, v in scelta.items() if k not in ['ev', 'prob', 'is_wta']}]

    db_principale['schedine'].append({
        'id': str(uuid.uuid4())[:8],
        'modello': 'sigma',
        'data_creazione': data_oggi_str,
        'importo': stake_kelly,
        'quota_totale': quota_totale,
        'ritorno_potenziale': round(stake_kelly * quota_totale, 2),
        'stato_schedina': 'in attesa',
        'telegram_inviato': True,
        'partite': partita_db
    })
    salva_database_principale(db_principale)
    print(f"SIGMA SHARP SALVATO: {scelta['squadra_casa']} - {scelta['squadra_trasferta']} ({scelta['pronostico']} @{quota_totale}) | EV +{round(scelta['ev']*100,1)}% | Stake {stake_kelly}€")

    if CHAT_ID and TELEGRAM_TOKEN != "chiave_default_sicurezza":
        msg = "<b>🎾 MODELLO SIGMA | TENNIS VALUE SHARP</b>\n\n"
        msg += f"🎾 <b>{scelta['data']} | {html.escape(scelta['squadra_casa'])} - {html.escape(scelta['squadra_trasferta'])}</b>\n"
        msg += f"🎯 <b>Giocata</b>: {html.escape(scelta['pronostico'])} (@{quota_totale})\n"
        msg += f"🏦 <b>Bookmaker</b>: {html.escape(scelta['bookmaker'])}\n"
        msg += f"📈 <b>Vantaggio Reale (+EV)</b>: +{round(scelta['ev']*100,1)}%\n"
        msg += f"💰 <b>Stake Kelly</b>: {stake_kelly}€\n\n"
        msg += "<b>#ModelloSigma #TennisBetting #PinnacleSharp</b>"
        try:
            requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
        except Exception as e:
            print(f"Errore Telegram Sigma: {e}")

if __name__ == "__main__":
    esegui_sigma_tennis()
