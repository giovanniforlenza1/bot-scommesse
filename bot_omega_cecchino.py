import requests
import json
import os
import uuid
import html
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "chiave_default_sicurezza")
OMEGA_CHAT_ID = os.environ.get("OMEGA_CHAT_ID") or os.environ.get("CHAT_ID")

campionati = [
    'soccer_italy_serie_a',
    'soccer_uefa_champs_league',
    'soccer_uefa_europa_league',
    'soccer_uefa_nations_league'
]

MAPPA_BOOKMAKER_ITALIA = {
    "unibet": "Unibet / Eurobet", "leovegas": "LeoVegas / Eurobet", "casumo": "Eurobet",
    "bwin": "Sisal / Bwin", "betsson": "Sisal / Betsson", "nordicbet": "Sisal / GoldBet",
    "williamhill": "William Hill", "888sport": "888sport", "betway": "Betway",
    "marathonbet": "Snai / Bet365", "pinnacle": "Bet365 / Snai", "coolbet": "GoldBet / PlanetWin365",
    "suprabets": "PlanetWin365", "everygame": "Snai", "betonlineag": "Bet365",
    "coral": "Eurobet", "ladbrokes": "Sisal", "paddypower": "Betfair Sport", "skybet": "SkyBet / Sisal"
}

TRADUZIONI_SQUADRE = {
    "Inter Milan": "Inter", "Internazionale": "Inter", "AC Milan": "Milan", "AS Roma": "Roma",
    "SSC Napoli": "Napoli", "SS Lazio": "Lazio", "Juventus FC": "Juventus", "Hellas Verona": "Verona",
    "Bologna FC": "Bologna", "ACF Fiorentina": "Fiorentina", "Fiorentina": "Fiorentina",
    "Torino FC": "Torino", "Genoa CFC": "Genoa", "Empoli FC": "Empoli",
    "Udinese Calcio": "Udinese", "Parma Calcio 1913": "Parma", "Como 1907": "Como",
    "Venezia FC": "Venezia", "US Lecce": "Lecce", "Cagliari Calcio": "Cagliari", "AC Monza": "Monza",
    "Atalanta BC": "Atalanta", "Manchester Utd": "Manchester United", "Nott'm Forest": "Nottingham Forest",
    "Spurs": "Tottenham", "Tottenham Hotspur": "Tottenham", "Newcastle Utd": "Newcastle",
    "Paris Saint Germain": "PSG", "Paris Saint-Germain": "PSG", "Bayern Munich": "Bayern Monaco",
    "Bayer Leverkusen": "Bayer Leverkusen", "Borussia Dortmund": "Dortmund", "RB Leipzig": "Lipsia",
    "Eintracht Frankfurt": "Francoforte", "Real Betis": "Betis Siviglia", "Real Sociedad": "Real Sociedad",
    "Athletic Club": "Athletic Bilbao", "Wolverhampton Wanderers": "Wolverhampton",
    "Sporting CP": "Sporting Lisbona", "PSV Eindhoven": "PSV", "Feyenoord Rotterdam": "Feyenoord",
    "Italy": "Italia", "France": "Francia", "Germany": "Germania", "Spain": "Spagna",
    "England": "Inghilterra", "Netherlands": "Olanda", "Belgium": "Belgio", "Portugal": "Portogallo",
    "Croatia": "Croazia", "Switzerland": "Svizzera", "Poland": "Polonia", "Denmark": "Danimarca",
    "Sweden": "Svezia", "Norway": "Norvegia", "Austria": "Austria", "Scotland": "Scozia",
    "Wales": "Galles", "Hungary": "Ungheria", "Turkey": "Turchia", "Albania": "Albania",
    "Serbia": "Serbia", "Greece": "Grecia", "Czech Republic": "Repubblica Ceca", "Ukraine": "Ucraina",
    "Republic of Ireland": "Irlanda", "Ireland": "Irlanda", "Northern Ireland": "Irlanda del Nord",
    "Finland": "Finlandia", "Iceland": "Islanda", "Bosnia and Herzegovina": "Bosnia",
    "Bosnia & Herzegovina": "Bosnia", "Romania": "Romania", "Slovakia": "Slovacchia", "Slovenia": "Slovenia"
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

def traduci_squadra(nome):
    nome_pulito = str(nome).strip()
    if nome_pulito in TRADUZIONI_SQUADRE:
        return TRADUZIONI_SQUADRE[nome_pulito]
    return nome_pulito.replace(" FC", "").replace(" AC", "").replace(" Calcio", "")

def formatta_nome_bookmaker(key_book, title_book):
    k = key_book.lower()
    for chiave, nome_ita in MAPPA_BOOKMAKER_ITALIA.items():
        if chiave in k or chiave in title_book.lower():
            return nome_ita
    return title_book

def carica_database_analisi():
    if os.path.exists('database_analisi.json'):
        with open('database_analisi.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def carica_database_principale():
    if os.path.exists('database.json'):
        with open('database.json', 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'capitale_iniziale': 200.0, 'schedine': []}

def salva_database_principale(db):
    with open('database.json', 'w', encoding='utf-8') as f:
        json.dump(db, f, indent=4, ensure_ascii=False)

def calcola_cassa_modello(db, modello):
    cassa = float(db.get('capitale_iniziale', 200.0))
    for s in db.get('schedine', []):
        if str(s.get('modello', '')).lower() == modello and s.get('stato_schedina') in ['vinta', 'persa']:
            imp = float(s.get('importo', 10.0))
            rit = float(s.get('ritorno_potenziale', 0.0))
            cassa += (rit - imp) if s['stato_schedina'] == 'vinta' else -imp
    return max(100.0, min(400.0, cassa))

def calcola_stake_kelly(cassa, prob, quota, min_perc=0.025, max_perc=0.045):
    b = quota - 1.0
    if b <= 0:
        return round(cassa * min_perc, 1)
    kelly_puro = ((b * prob) - (1.0 - prob)) / b
    # Quarter-Kelly prudente per abbattere i drawdown
    perc = max(min_perc, min(max_perc, kelly_puro * 0.25))
    return round(cassa * perc, 1)

def ottieni_partite_gia_giocate(db, modello_target):
    id_giocati = set()
    match_giocati = set()
    for s in db.get('schedine', []):
        if s.get('modello') == modello_target:
            for p in s.get('partite', []):
                if p.get('id_partita'):
                    id_giocati.add(str(p.get('id_partita')))
                c = str(p.get('squadra_casa', '')).lower().strip()
                t = str(p.get('squadra_trasferta', '')).lower().strip()
                if c and t:
                    match_giocati.add(f"{c} - {t}")
    return id_giocati, match_giocati

def priorita_lega(lega):
    return 0 if 'italy_serie_a' in lega else 1

def esegui_cecchino():
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    data_oggi_str = oggi.strftime("%d/%m/%Y")

    inizio_finestra = oggi + timedelta(minutes=30)
    limite_temporale = oggi + timedelta(days=3)

    db_principale = carica_database_principale()

    if any(s.get('modello') == 'omega' and s.get('data_creazione') == data_oggi_str for s in db_principale.get('schedine', [])):
        print(f"[OMEGA] Giocata del {data_oggi_str} già presente nel database. Salto.")
        return

    db_analisi = carica_database_analisi()
    if not db_analisi or not db_analisi.get('analisi'):
        with open('omega_oggi.json', 'w', encoding='utf-8') as fo:
            json.dump([], fo)
        print("[OMEGA NO-BET] Nessuna analisi disponibile.")
        return

    id_gia_giocati, match_gia_giocati = ottieni_partite_gia_giocate(db_principale, 'omega')
    candidati_valore = []

    for camp in campionati:
        url_template = f"https://api.the-odds-api.com/v4/sports/{camp}/odds/?apiKey=API_KEY_SEGRETA&regions=eu,uk&markets=h2h"
        partite_live = esegui_richiesta_api(url_template)
        if not partite_live:
            continue

        for p_live in partite_live:
            data_ita = datetime.strptime(p_live['commence_time'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso_italia)
            if data_ita < inizio_finestra or data_ita > limite_temporale:
                continue

            nome_casa_ita = traduci_squadra(p_live['home_team'])
            nome_trasf_ita = traduci_squadra(p_live['away_team'])
            match_intero = f"{nome_casa_ita} - {nome_trasf_ita}"

            if str(p_live['id']) in id_gia_giocati or match_intero.lower() in match_gia_giocati:
                continue

            analisi_match = next((a for a in db_analisi['analisi'] if a.get('id_partita') == p_live['id'] or a.get('match') == match_intero), None)
            if not analisi_match:
                continue

            pronostico_richiesto = analisi_match['consiglio_algoritmo']
            quota_equa = float(analisi_match.get('quota_equa', 1.70))
            prob_reale = float(analisi_match.get('probabilita_reale', 50.0)) / 100.0
            fonte_sharp = bool(analisi_match.get('fonte_sharp', False))

            # Tetto anti-anomalia (evita quote sbagliate/vecchie dei feed)
            tetto_massimo_reale = min(2.25, round(quota_equa * 1.15, 2))
            miglior_quota = 0.0
            book_vincente = "Bet365 / Snai"

            target_sq = pronostico_richiesto.lower().replace("vittoria ", "").strip()

            for book in p_live.get('bookmakers', []):
                titolo_book = book.get('title', '')
                key_book = book.get('key', '').lower()
                if 'exchange' in titolo_book.lower() or 'betfair' in key_book or 'matchbook' in key_book:
                    continue
                for mercato in book.get('markets', []):
                    if mercato.get('key') != 'h2h':
                        continue
                    for out in mercato.get('outcomes', []):
                        q_attuale = out.get('price', 0)
                        if q_attuale > tetto_massimo_reale:
                            continue
                        if traduci_squadra(out.get('name', '')).lower() == target_sq:
                            if q_attuale > miglior_quota:
                                miglior_quota = q_attuale
                                book_vincente = formatta_nome_bookmaker(key_book, titolo_book)

            # FILTRO SINGOLA DI VALORE PURO (+EV REALE, NESSUNA DOPPIA FORZATA)
            soglia_ev = 0.015 if fonte_sharp else 0.025
            if 1.48 <= miglior_quota <= 2.20 and prob_reale >= 0.46:
                ev_reale = (prob_reale * miglior_quota) - 1.0
                if ev_reale >= soglia_ev:
                    giorni_attesa = max(0, (data_ita.date() - oggi.date()).days)
                    candidati_valore.append({
                        'id_partita': p_live['id'],
                        'data': data_ita.strftime("%d/%m %H:%M"),
                        'giorni_attesa': giorni_attesa,
                        'squadra_casa': nome_casa_ita,
                        'squadra_trasferta': nome_trasf_ita,
                        'pronostico': pronostico_richiesto,
                        'quota': round(miglior_quota, 2),
                        'bookmaker': book_vincente,
                        'prob': prob_reale,
                        'ev': round(ev_reale, 4),
                        'lega': camp,
                        'stato': 'in attesa',
                        'risultato_reale': ''
                    })

    if not candidati_valore:
        with open('omega_oggi.json', 'w', encoding='utf-8') as fo:
            json.dump([], fo)
        print("[OMEGA NO-BET] Nessuna singola con +EV reale rispetto a Pinnacle oggi. Cassa protetta!")
        return

    ordinati = sorted(candidati_valore, key=lambda x: (1 if x['giorni_attesa'] > 1 else 0, priorita_lega(x['lega']), -x['ev']))
    scelta = ordinati[0]

    cassa_omega = calcola_cassa_modello(db_principale, 'omega')
    stake_consigliato = calcola_stake_kelly(cassa_omega, scelta['prob'], scelta['quota'], 0.025, 0.045)
    quota_totale = scelta['quota']

    partita_reale = [{k: v for k, v in scelta.items() if k not in ['ev', 'prob', 'giorni_attesa']}]
    with open('omega_oggi.json', 'w', encoding='utf-8') as fo:
        json.dump([scelta['id_partita']], fo)

    db_principale['schedine'].append({
        'id': str(uuid.uuid4())[:8],
        'modello': 'omega',
        'data_creazione': data_oggi_str,
        'importo': stake_consigliato,
        'quota_totale': quota_totale,
        'ritorno_potenziale': round(stake_consigliato * quota_totale, 2),
        'stato_schedina': 'in attesa',
        'partite': partita_reale
    })
    salva_database_principale(db_principale)
    print(f"OMEGA SHARP SALVATO: {scelta['squadra_casa']} - {scelta['squadra_trasferta']} ({scelta['pronostico']} @{quota_totale}) | EV +{round(scelta['ev']*100,1)}% | Stake {stake_consigliato}€")

    msg = "<b>🎯 MODELLO OMEGA | VALUE SINGOLA SHARP</b>\n\n"
    msg += f"⚽ <b>{scelta['data']} | {html.escape(scelta['squadra_casa'])} - {html.escape(scelta['squadra_trasferta'])}</b>\n"
    msg += f"🔥 <b>Giocata</b>: {html.escape(scelta['pronostico'])} (@{quota_totale})\n"
    msg += f"🏦 <b>Bookmaker</b>: {html.escape(scelta['bookmaker'])}\n"
    msg += f"📈 <b>Vantaggio Reale (+EV)</b>: +{round(scelta['ev']*100, 1)}%\n"
    msg += f"💰 <b>Stake Kelly</b>: {stake_consigliato}€\n\n"
    msg += "<b>#ModelloOmega #ValueBetting #PinnacleSharp</b>"

    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": OMEGA_CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(f"Errore Telegram Omega: {e}")

if __name__ == "__main__":
    esegui_cecchino()
