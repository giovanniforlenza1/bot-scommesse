import requests
import json
import os
import uuid
import html
import statistics
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "chiave_default_sicurezza")
CHAT_ID = os.environ.get("CHAT_ID")

campionati = [
    'soccer_italy_serie_a',
    'soccer_uefa_champs_league',
    'soccer_uefa_europa_league',
    'soccer_uefa_nations_league'
]

MAPPA_CAMPIONATI_ESPN = {
    'soccer_italy_serie_a': 'ita.1',
    'soccer_uefa_champs_league': 'uefa.champions',
    'soccer_uefa_europa_league': 'uefa.europa',
    'soccer_uefa_nations_league': 'uefa.nations'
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

def normalizza_nome(nome):
    n = traduci_squadra(nome).lower()
    for p in ["calcio", "fc", "ac", "sc", "cf", "1907", "1913", "bc", "us", "ss", "cfc", "as"]:
        n = n.replace(f" {p}", "").replace(f"{p} ", "")
    return n.strip()

def power_devig(quote):
    raw = [1.0 / q for q in quote if q > 1.0]
    if len(raw) != len(quote):
        return None
    somma = sum(raw)
    if somma <= 1.0:
        return [r / somma for r in raw]
    lo, hi = 1.0, 5.0
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if sum(r ** mid for r in raw) > 1.0:
            lo = mid
        else:
            hi = mid
    k = (lo + hi) / 2.0
    probs = [r ** k for r in raw]
    tot = sum(probs)
    return [p / tot for p in probs]

def scarica_giorno_espn_gol(args):
    lega_espn, d_str = args
    ris = []
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lega_espn}/scoreboard?dates={d_str}"
    try:
        res = requests.get(url, timeout=4)
        if res.status_code != 200:
            return ris
        for ev in res.json().get('events', []):
            comp = ev.get('competitions', [{}])[0]
            if not comp.get('status', {}).get('type', {}).get('completed', False):
                continue
            teams = comp.get('competitors', [])
            if len(teams) < 2:
                continue
            nomi_t = []
            tot_gol = 0
            for t in teams:
                n_norm = normalizza_nome(t.get('team', {}).get('displayName', ''))
                sc_str = str(t.get('score', '0')).strip()
                g_val = int(float(sc_str)) if sc_str.isdigit() else 0
                tot_gol += g_val
                nomi_t.append(n_norm)
            ris.append((nomi_t, tot_gol))
    except:
        pass
    return ris

def costruisci_storico_gol_30gg_espn():
    storico_gol = {}
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    tasks = [(lega, (oggi - timedelta(days=i)).strftime("%Y%m%d")) for lega in MAPPA_CAMPIONATI_ESPN.values() for i in range(1, 31)]

    with ThreadPoolExecutor(max_workers=10) as ex:
        for batch in ex.map(scarica_giorno_espn_gol, tasks):
            for nomi_t, tot_gol in batch:
                for n_norm in nomi_t:
                    storico_gol.setdefault(n_norm, []).append(tot_gol)
    return storico_gol

def media_gol_squadra(storico_gol, squadra_ita):
    n_cerca = normalizza_nome(squadra_ita)
    if n_cerca in storico_gol and len(storico_gol[n_cerca]) >= 2:
        return sum(storico_gol[n_cerca]) / len(storico_gol[n_cerca])
    for k, lista_g in storico_gol.items():
        if len(n_cerca) >= 3 and (n_cerca in k or k in n_cerca) and len(lista_g) >= 2:
            return sum(lista_g) / len(lista_g)
    return None

def carica_partite_omega_attive(db):
    id_omega = set()
    match_omega = set()
    if os.path.exists('omega_oggi.json'):
        try:
            with open('omega_oggi.json', 'r', encoding='utf-8') as f:
                for mid in json.load(f):
                    id_omega.add(str(mid))
        except:
            pass
    for s in db.get('schedine', []):
        if s.get('modello') == 'omega' and s.get('stato_schedina') == 'in attesa':
            for p in s.get('partite', []):
                if p.get('id_partita'):
                    id_omega.add(str(p.get('id_partita')))
                c = str(p.get('squadra_casa', '')).lower().strip()
                t = str(p.get('squadra_trasferta', '')).lower().strip()
                if c and t:
                    match_omega.add(f"{c} - {t}")
    return id_omega, match_omega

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

def calcola_stake_kelly(cassa, prob, quota, min_perc=0.02, max_perc=0.04):
    b = quota - 1.0
    if b <= 0:
        return round(cassa * min_perc, 1)
    kelly_puro = ((b * prob) - (1.0 - prob)) / b
    perc = max(min_perc, min(max_perc, kelly_puro * 0.20))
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

def esegui_alpha():
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    data_oggi_str = oggi.strftime("%d/%m/%Y")

    inizio_finestra = oggi + timedelta(minutes=30)
    limite_temporale = oggi + timedelta(days=3)

    db_principale = carica_database_principale()

    if any(s.get('modello') == 'alpha' and s.get('data_creazione') == data_oggi_str for s in db_principale.get('schedine', [])):
        print(f"[ALPHA] Giocata del {data_oggi_str} già presente nel database. Salto.")
        return

    id_omega_attivi, match_omega_attivi = carica_partite_omega_attive(db_principale)
    id_gia_giocati, match_gia_giocati = ottieni_partite_gia_giocate(db_principale, 'alpha')
    storico_gol = costruisci_storico_gol_30gg_espn()
    candidati_alpha = []

    for camp in campionati:
        url_template = f"https://api.the-odds-api.com/v4/sports/{camp}/odds/?apiKey=API_KEY_SEGRETA&regions=eu,uk&markets=h2h,totals"
        partite = esegui_richiesta_api(url_template)
        if not partite:
            continue

        for p in partite:
            data_ita = datetime.strptime(p['commence_time'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso_italia)
            if data_ita < inizio_finestra or data_ita > limite_temporale:
                continue

            casa_orig, trasf_orig = p['home_team'], p['away_team']
            casa_ita, trasf_ita = traduci_squadra(casa_orig), traduci_squadra(trasf_orig)
            match_intero = f"{casa_ita} - {trasf_ita}".lower()

            if str(p['id']) in id_gia_giocati or match_intero in match_gia_giocati:
                continue

            # Anti-correlazione per mercato: se Omega gioca questo match, Alpha valuta SOLO mercati Gol reali
            match_su_omega = (str(p['id']) in id_omega_attivi) or (match_intero in match_omega_attivi)

            pinnacle_h2h = None
            q1_list, qx_list, q2_list = [], [], []
            # totals_per_linea[point] = {'over': [], 'under': [], 'pin': (qo, qu)}
            totals_per_linea = {}

            for book in p.get('bookmakers', []):
                key_b = book.get('key', '').lower()
                title_b = book.get('title', '').lower()
                if 'exchange' in title_b or 'betfair' in key_b or 'matchbook' in key_b:
                    continue
                for m in book.get('markets', []):
                    if m['key'] == 'h2h':
                        q1, qx, q2 = None, None, None
                        for out in m['outcomes']:
                            if out['name'] == casa_orig: q1 = out['price']
                            elif out['name'] == trasf_orig: q2 = out['price']
                            elif out['name'].lower() == 'draw': qx = out['price']
                        if q1 and qx and q2:
                            if key_b == 'pinnacle':
                                pinnacle_h2h = (q1, qx, q2)
                            q1_list.append(q1); qx_list.append(qx); q2_list.append(q2)
                    elif m['key'] == 'totals':
                        per_pt = {}
                        for out in m['outcomes']:
                            pt = out.get('point')
                            if pt is None:
                                continue
                            pt_f = round(float(pt), 1)
                            if pt_f not in [1.5, 2.5, 3.5]:
                                continue
                            per_pt.setdefault(pt_f, {})[out['name'].lower()] = out['price']
                        for pt_f, vals in per_pt.items():
                            if 'over' in vals and 'under' in vals:
                                slot = totals_per_linea.setdefault(pt_f, {'over': [], 'under': [], 'pin': None})
                                slot['over'].append(vals['over'])
                                slot['under'].append(vals['under'])
                                if key_b == 'pinnacle':
                                    slot['pin'] = (vals['over'], vals['under'])

            mc_gol = media_gol_squadra(storico_gol, casa_ita)
            mt_gol = media_gol_squadra(storico_gol, trasf_ita)
            media_gol_reale = ((mc_gol + mt_gol) / 2.0) if (mc_gol is not None and mt_gol is not None) else None

            opzioni_reali = []

            # 1. MERCATI H2H REALI (solo se non presidiato da Omega)
            if not match_su_omega:
                probs_h2h = None
                if pinnacle_h2h:
                    probs_h2h = power_devig(list(pinnacle_h2h))
                elif len(q1_list) >= 3:
                    probs_h2h = power_devig([statistics.median(q1_list), statistics.median(qx_list), statistics.median(q2_list)])

                if probs_h2h:
                    p1_r, _, p2_r = probs_h2h
                    q1_fair, q2_fair = 1.0 / p1_r, 1.0 / p2_r
                    q1_max = max([q for q in q1_list if q <= q1_fair * 1.15], default=0)
                    q2_max = max([q for q in q2_list if q <= q2_fair * 1.15], default=0)

                    if 1.28 <= q1_max <= 1.78 and p1_r >= 0.56:
                        ev1 = (p1_r * q1_max) - 1.0
                        if ev1 >= -0.01:
                            opzioni_reali.append((f"Vittoria {casa_ita}", round(q1_max, 2), p1_r, ev1, "1X2"))

                    if 1.28 <= q2_max <= 1.78 and p2_r >= 0.56:
                        ev2 = (p2_r * q2_max) - 1.0
                        if ev2 >= -0.01:
                            opzioni_reali.append((f"Vittoria {trasf_ita}", round(q2_max, 2), p2_r, ev2, "1X2"))

            # 2. MERCATI TOTALS REALI (Over/Under 1.5, 2.5, 3.5 SOLO da quote reali bookmaker!)
            for pt_f, slot in totals_per_linea.items():
                probs_ou = None
                if slot['pin']:
                    probs_ou = power_devig(list(slot['pin']))
                elif len(slot['over']) >= 3:
                    probs_ou = power_devig([statistics.median(slot['over']), statistics.median(slot['under'])])

                if not probs_ou:
                    continue

                p_ov, p_un = probs_ou
                qo_fair, qu_fair = 1.0 / p_ov, 1.0 / p_un
                qo_max = max([q for q in slot['over'] if q <= qo_fair * 1.15], default=0)
                qu_max = max([q for q in slot['under'] if q <= qu_fair * 1.15], default=0)

                # Conferma ESPN sui gol reali degli ultimi 30 giorni
                ok_over = (media_gol_reale is None) or (media_gol_reale >= (pt_f - 0.35))
                ok_under = (media_gol_reale is None) or (media_gol_reale <= (pt_f + 0.55))

                if ok_over and 1.28 <= qo_max <= 1.78 and p_ov >= 0.56:
                    ev_o = (p_ov * qo_max) - 1.0
                    if ev_o >= -0.01:
                        fam = "OVER15" if pt_f == 1.5 else "OVER"
                        opzioni_reali.append((f"Over {pt_f} Gol", round(qo_max, 2), p_ov, ev_o, fam))

                if ok_under and 1.28 <= qu_max <= 1.78 and p_un >= 0.56:
                    ev_u = (p_un * qu_max) - 1.0
                    if ev_u >= -0.01:
                        opzioni_reali.append((f"Under {pt_f} Gol", round(qu_max, 2), p_un, ev_u, "UNDER"))

            if not opzioni_reali:
                continue

            # Sceglie il mercato con il miglior EV reale su questa partita
            opzioni_reali.sort(key=lambda x: -x[3])
            pick, quota, prob_r, ev_r, fam = opzioni_reali[0]
            giorni_attesa = max(0, (data_ita.date() - oggi.date()).days)

            candidati_alpha.append({
                'id_partita': p['id'],
                'data': data_ita.strftime("%d/%m %H:%M"),
                'giorni_attesa': giorni_attesa,
                'squadra_casa': casa_ita,
                'squadra_trasferta': trasf_ita,
                'pronostico': pick,
                'quota': quota,
                'prob': prob_r,
                'ev': ev_r,
                'famiglia': fam,
                'lega': camp,
                'stato': 'in attesa',
                'risultato_reale': ''
            })

    if len(candidati_alpha) < 2:
        print("[ALPHA NO-BET] Meno di 2 gambe reali di valore trovate. Cassa protetta!")
        return

    # COSTRUZIONE DOPPIA MIRATA (STRICTLY 2 EVENTI, QUOTA 1.75 - 2.65, +EV COMBINATO REALE >= +1.5%)
    miglior_coppia = None
    miglior_score = -999.0

    for i in range(len(candidati_alpha)):
        for j in range(i + 1, len(candidati_alpha)):
            c1, c2 = candidati_alpha[i], candidati_alpha[j]
            if c1['id_partita'] == c2['id_partita']:
                continue
            # Massimo un solo Over 1.5 per schedina
            if c1['famiglia'] == "OVER15" and c2['famiglia'] == "OVER15":
                continue

            q_comb = round(c1['quota'] * c2['quota'], 2)
            if not (1.75 <= q_comb <= 2.65):
                continue

            p_comb = c1['prob'] * c2['prob']
            ev_comb = (p_comb * q_comb) - 1.0
            if ev_comb < 0.015:
                continue

            penalita_attesa = 0.015 if (c1['giorni_attesa'] > 1 or c2['giorni_attesa'] > 1) else 0.0
            bonus_serie_a = 0.01 if (priorita_lega(c1['lega']) == 0 or priorita_lega(c2['lega']) == 0) else 0.0
            score = ev_comb + (p_comb * 0.05) + bonus_serie_a - penalita_attesa

            if score > miglior_score:
                miglior_score = score
                miglior_coppia = (c1, c2, q_comb, p_comb, ev_comb)

    if not miglior_coppia:
        print("[ALPHA NO-BET] Nessuna doppia raggiunge +EV reale >= +1.5% in fascia @1.75-@2.65. Cassa protetta!")
        return

    c1, c2, quota_totale, prob_totale, ev_totale = miglior_coppia
    selezionati = [c1, c2]

    cassa_alpha = calcola_cassa_modello(db_principale, 'alpha')
    stake = calcola_stake_kelly(cassa_alpha, prob_totale, quota_totale, 0.02, 0.04)

    partite_pulite = [{k: v for k, v in c.items() if k not in ['prob', 'ev', 'giorni_attesa', 'famiglia']} for c in selezionati]

    db_principale['schedine'].append({
        'id': str(uuid.uuid4())[:8],
        'modello': 'alpha',
        'data_creazione': data_oggi_str,
        'importo': stake,
        'quota_totale': quota_totale,
        'ritorno_potenziale': round(stake * quota_totale, 2),
        'stato_schedina': 'in attesa',
        'telegram_inviato': True,
        'partite': partite_pulite
    })
    salva_database_principale(db_principale)
    print(f"ALPHA SHARP SALVATO: Doppia @{quota_totale} | EV +{round(ev_totale*100,1)}% | Stake {stake}€")

    msg = f"<b>🚀 MODELLO ALPHA | DOPPIA ADATTIVA SHARP</b>\n\n📊 <b>Moltiplicatore Totale</b>: @{quota_totale}\n📈 <b>Vantaggio Reale (+EV)</b>: +{round(ev_totale*100,1)}%\n💰 <b>Stake Kelly</b>: {stake}€\n\n"
    for c in partite_pulite:
        msg += f"⚽ <b>{c['data']} | {html.escape(c['squadra_casa'])} - {html.escape(c['squadra_trasferta'])}</b>\n🛡️ <b>Scelta</b>: {html.escape(c['pronostico'])} (@{c['quota']})\n\n"
    msg += "<b>#ModelloAlpha #ValueBetting #DoppiaSharp</b>"

    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(f"Errore Telegram Alpha: {e}")

if __name__ == "__main__":
    esegui_alpha()
