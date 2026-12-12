import requests
import json
import os
import uuid
import math
import html
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "chiave_default_sicurezza")
CHAT_ID = os.environ.get("CHAT_ID") or os.environ.get("OMEGA_CHAT_ID")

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

BASELINE_LEGA = {
    'soccer_italy_serie_a': (9.6, 4.5),
    'soccer_uefa_champs_league': (9.3, 3.9),
    'soccer_uefa_europa_league': (9.5, 4.3),
    'soccer_uefa_nations_league': (9.2, 4.1)
}

TRADUZIONI_SQUADRE = {
    "Inter Milan": "Inter", "Internazionale": "Inter", "AC Milan": "Milan", "AS Roma": "Roma",
    "SSC Napoli": "Napoli", "SS Lazio": "Lazio", "Juventus FC": "Juventus",
    "Hellas Verona": "Verona", "Bologna FC": "Bologna", "ACF Fiorentina": "Fiorentina", "Fiorentina": "Fiorentina",
    "Torino FC": "Torino", "Genoa CFC": "Genoa", "Empoli FC": "Empoli",
    "Udinese Calcio": "Udinese", "Parma Calcio 1913": "Parma", "Venezia FC": "Venezia",
    "Como 1907": "Como", "US Lecce": "Lecce", "Cagliari Calcio": "Cagliari", "AC Monza": "Monza",
    "Atalanta BC": "Atalanta", "Manchester Utd": "Manchester United", "Manchester United FC": "Manchester United",
    "Nott'm Forest": "Nottingham Forest", "Spurs": "Tottenham", "Tottenham Hotspur": "Tottenham",
    "Newcastle Utd": "Newcastle", "Newcastle United": "Newcastle", "Paris Saint Germain": "PSG",
    "Paris Saint-Germain": "PSG", "Bayern Munich": "Bayern Monaco", "Bayer Leverkusen": "Bayer Leverkusen",
    "Borussia Dortmund": "Dortmund", "RB Leipzig": "Lipsia", "Eintracht Frankfurt": "Francoforte",
    "Real Betis": "Betis Siviglia", "Real Sociedad": "Real Sociedad", "Atletico Madrid": "Atletico Madrid",
    "Athletic Club": "Athletic Bilbao", "Sporting CP": "Sporting Lisbona",
    "PSV Eindhoven": "PSV", "Feyenoord Rotterdam": "Feyenoord",
    "Wolverhampton Wanderers": "Wolverhampton", "Wolves": "Wolverhampton",
    "Brighton and Hove Albion": "Brighton", "West Ham United": "West Ham",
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

def scarica_giorno_espn_beta(args):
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

            dati_match = []
            for t in teams:
                nome_norm = normalizza_nome(t.get('team', {}).get('displayName', ''))
                corners, cards = None, 0
                ha_cards = False
                for s in t.get('statistics', []):
                    nome_s = str(s.get('name', '')).lower()
                    val_str = str(s.get('displayValue', '0')).strip()
                    val = int(float(val_str)) if val_str.replace('.', '', 1).isdigit() else 0
                    if nome_s in ['woncorners', 'cornerkicks', 'corners']:
                        corners = val
                    elif nome_s in ['yellowcards', 'redcards']:
                        cards += val
                        ha_cards = True
                dati_match.append({'nome': nome_norm, 'corners': corners, 'cards': cards if ha_cards else None})
            ris.append(dati_match)
    except:
        pass
    return ris

def costruisci_storico_35_giorni_espn():
    """Scansione parallela su 35 giorni reali (almeno 3-5 match per squadra)"""
    storico = {}
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    tasks = [(lega, (oggi - timedelta(days=i)).strftime("%Y%m%d")) for lega in MAPPA_CAMPIONATI_ESPN.values() for i in range(1, 36)]

    with ThreadPoolExecutor(max_workers=10) as ex:
        for batch in ex.map(scarica_giorno_espn_beta, tasks):
            for dati_match in batch:
                t0, t1 = dati_match[0], dati_match[1]
                if t0['corners'] is not None and t1['corners'] is not None:
                    tot_c = t0['corners'] + t1['corners']
                    storico.setdefault(t0['nome'], {'tot_corners': [], 'tot_cards': []})['tot_corners'].append(tot_c)
                    storico.setdefault(t1['nome'], {'tot_corners': [], 'tot_cards': []})['tot_corners'].append(tot_c)
                if t0['cards'] is not None and t1['cards'] is not None:
                    tot_k = t0['cards'] + t1['cards']
                    storico.setdefault(t0['nome'], {'tot_corners': [], 'tot_cards': []})['tot_cards'].append(tot_k)
                    storico.setdefault(t1['nome'], {'tot_corners': [], 'tot_cards': []})['tot_cards'].append(tot_k)

    print(f"[BETA 3.0] Squadre analizzate nello storico ESPN (35gg): {len(storico)}")
    return storico

def cerca_stat_squadra(storico, squadra_ita):
    n_cerca = normalizza_nome(squadra_ita)
    if n_cerca in storico:
        return storico[n_cerca]
    for k, dati in storico.items():
        if len(n_cerca) >= 3 and (n_cerca in k or k in n_cerca):
            return dati
    return None

def prob_negbin_under(mu, linea, phi=1.35):
    """Binomiale Negativa (modella la sovradispersione reale di angoli/cartellini meglio della Poisson pura)"""
    soglia = int(math.floor(linea))
    if mu <= 0:
        return 1.0
    r = mu / (phi - 1.0)
    p = 1.0 / phi
    tot = 0.0
    for k in range(soglia + 1):
        log_pmf = math.lgamma(k + r) - math.lgamma(k + 1) - math.lgamma(r) + r * math.log(p) + k * math.log(1.0 - p)
        tot += math.exp(log_pmf)
    return min(1.0, max(0.0, tot))

def prob_negbin_over(mu, linea, phi=1.35):
    return 1.0 - prob_negbin_under(mu, linea, phi)

def media_bayesiana(lista_valori, baseline, k_shrink=3.0):
    n = len(lista_valori)
    if n == 0:
        return baseline
    media_campione = sum(lista_valori) / n
    w = n / (n + k_shrink)
    return (w * media_campione) + ((1.0 - w) * baseline)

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

def esegui_beta():
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    data_oggi_str = oggi.strftime("%d/%m/%Y")

    inizio_finestra = oggi + timedelta(minutes=30)
    limite_temporale = oggi + timedelta(days=3)

    db_principale = carica_database_principale()

    if any(s.get('modello') == 'beta' and s.get('data_creazione') == data_oggi_str for s in db_principale.get('schedine', [])):
        print(f"[BETA] Giocata del {data_oggi_str} già presente nel database. Salto.")
        return

    id_gia_giocati, match_gia_giocati = ottieni_partite_gia_giocate(db_principale, 'beta')
    storico_espn = costruisci_storico_35_giorni_espn()
    candidati_beta = []

    for camp in campionati:
        url_template = f"https://api.the-odds-api.com/v4/sports/{camp}/odds/?apiKey=API_KEY_SEGRETA&regions=eu,uk&markets=h2h"
        partite = esegui_richiesta_api(url_template)
        if not partite:
            continue

        base_c_lega, base_k_lega = BASELINE_LEGA.get(camp, (9.5, 4.3))

        for p in partite:
            data_ita = datetime.strptime(p['commence_time'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso_italia)
            if data_ita < inizio_finestra or data_ita > limite_temporale:
                continue

            casa_orig, trasf_orig = p['home_team'], p['away_team']
            casa_ita, trasf_ita = traduci_squadra(casa_orig), traduci_squadra(trasf_orig)
            match_intero = f"{casa_ita} - {trasf_ita}".lower()

            if str(p['id']) in id_gia_giocati or match_intero in match_gia_giocati:
                continue

            q1_list, q2_list = [], []
            for book in p.get('bookmakers', []):
                if 'exchange' in book.get('title', '').lower():
                    continue
                for m in book.get('markets', []):
                    if m['key'] == 'h2h':
                        for out in m['outcomes']:
                            if out['name'] == casa_orig: q1_list.append(out['price'])
                            elif out['name'] == trasf_orig: q2_list.append(out['price'])

            if not q1_list or not q2_list:
                continue

            q1_med = sum(q1_list) / len(q1_list)
            q2_med = sum(q2_list) / len(q2_list)
            fav_q = min(q1_med, q2_med)
            diff_quote = abs(q1_med - q2_med)
            giorni_attesa = max(0, (data_ita.date() - oggi.date()).days)

            st_casa = cerca_stat_squadra(storico_espn, casa_ita)
            st_trasf = cerca_stat_squadra(storico_espn, trasf_ita)

            opzioni_match = []

            # 1. ANGOLI: richiede ALMENO 3 partite reali negli ultimi 35gg per ENTRAMBE le squadre
            if st_casa and st_trasf and len(st_casa['tot_corners']) >= 3 and len(st_trasf['tot_corners']) >= 3:
                c_casa = media_bayesiana(st_casa['tot_corners'], base_c_lega, k_shrink=3.0)
                c_trasf = media_bayesiana(st_trasf['tot_corners'], base_c_lega, k_shrink=3.0)
                mu_c = (c_casa + c_trasf) / 2.0

                if fav_q <= 1.42 and diff_quote >= 2.8:
                    mu_c += 0.55
                elif diff_quote <= 0.65 and 'uefa' in camp:
                    mu_c -= 0.45

                for nome_p, tipo, linea, q_rif in [
                    ("Over 8.5 Calci d'Angolo", "O", 8.5, 1.58),
                    ("Over 9.5 Calci d'Angolo", "O", 9.5, 1.80),
                    ("Under 10.5 Calci d'Angolo", "U", 10.5, 1.58),
                    ("Under 9.5 Calci d'Angolo", "U", 9.5, 1.75)
                ]:
                    prob = prob_negbin_over(mu_c, linea, 1.35) if tipo == "O" else prob_negbin_under(mu_c, linea, 1.35)
                    break_even = 1.0 / q_rif
                    edge = (prob * q_rif) - 1.0
                    # Soglia rigida: almeno +5% sopra il break-even reale!
                    if prob >= (break_even + 0.05) and edge >= 0.075:
                        opzioni_match.append((nome_p, q_rif, prob, edge))

            # 2. CARTELLINI: richiede ALMENO 3 partite reali negli ultimi 35gg per ENTRAMBE le squadre
            if st_casa and st_trasf and len(st_casa['tot_cards']) >= 3 and len(st_trasf['tot_cards']) >= 3:
                k_casa = media_bayesiana(st_casa['tot_cards'], base_k_lega, k_shrink=3.0)
                k_trasf = media_bayesiana(st_trasf['tot_cards'], base_k_lega, k_shrink=3.0)
                mu_k = (k_casa + k_trasf) / 2.0

                if diff_quote <= 0.75:
                    mu_k += 0.35
                elif fav_q <= 1.30:
                    mu_k -= 0.40

                for nome_p, tipo, linea, q_rif in [
                    ("Over 3.5 Cartellini Totali", "O", 3.5, 1.60),
                    ("Under 4.5 Cartellini Totali", "U", 4.5, 1.58)
                ]:
                    prob = prob_negbin_over(mu_k, linea, 1.30) if tipo == "O" else prob_negbin_under(mu_k, linea, 1.30)
                    break_even = 1.0 / q_rif
                    edge = (prob * q_rif) - 1.0
                    if prob >= (break_even + 0.05) and edge >= 0.075:
                        opzioni_match.append((nome_p, q_rif, prob, edge))

            if not opzioni_match:
                continue

            opzioni_match.sort(key=lambda x: -x[3])
            best_pick, best_q, best_prob, best_edge = opzioni_match[0]

            candidati_beta.append({
                'id_partita': p['id'],
                'data': data_ita.strftime("%d/%m %H:%M"),
                'giorni_attesa': giorni_attesa,
                'lega': camp,
                'squadra_casa': casa_ita,
                'squadra_trasferta': trasf_ita,
                'pronostico': best_pick,
                'quota': best_q,
                'prob': best_prob,
                'edge': best_edge
            })

    if not candidati_beta:
        print("[BETA 3.0 NO-BET] Nessun mismatch statistico netto (Prob >= Break-Even + 5% su campione >= 3 match). Cassa protetta!")
        return

    candidati_beta.sort(key=lambda x: (1 if x['giorni_attesa'] > 1 else 0, priorita_lega(x['lega']), -x['edge']))
    miglior_operazione = candidati_beta[0]
    p_win = miglior_operazione['prob']
    q_scelta = miglior_operazione['quota']

    cassa_beta = calcola_cassa_modello(db_principale, 'beta')
    b = q_scelta - 1.0
    kelly_puro = max(0.0, ((b * p_win) - (1.0 - p_win)) / b)
    # Stake conservativo su mercati ad alta varianza (2% - 3.75% della cassa)
    stake_kelly = round(cassa_beta * max(0.02, min(0.0375, kelly_puro * 0.20)), 1)

    partita_reale = [{
        'id_partita': miglior_operazione['id_partita'],
        'data': miglior_operazione['data'],
        'squadra_casa': miglior_operazione['squadra_casa'],
        'squadra_trasferta': miglior_operazione['squadra_trasferta'],
        'pronostico': miglior_operazione['pronostico'],
        'quota': q_scelta,
        'lega': miglior_operazione['lega'],
        'stato': 'in attesa',
        'risultato_reale': ''
    }]

    db_principale['schedine'].append({
        'id': str(uuid.uuid4())[:8],
        'modello': 'beta',
        'data_creazione': data_oggi_str,
        'importo': stake_kelly,
        'quota_totale': q_scelta,
        'ritorno_potenziale': round(stake_kelly * q_scelta, 2),
        'stato_schedina': 'in attesa',
        'partite': partita_reale
    })
    salva_database_principale(db_principale)
    print(f"BETA 3.0 SALVATO: {miglior_operazione['squadra_casa']} - {miglior_operazione['squadra_trasferta']} -> {miglior_operazione['pronostico']} (@{q_scelta}) | Prob {round(p_win*100,1)}% | Stake {stake_kelly}€")

    c_casa = html.escape(miglior_operazione['squadra_casa'])
    c_trasf = html.escape(miglior_operazione['squadra_trasferta'])
    c_pron = html.escape(miglior_operazione['pronostico'])

    msg = "<b>⚡ MODELLO BETA 3.0 | SELETTIVO NEG-BIN</b>\n\n"
    msg += f"⚽ <b>{miglior_operazione['data']} | {c_casa} - {c_trasf}</b>\n"
    msg += f"🎯 <b>Singola ad Alta Confidenza</b>: {c_pron}\n"
    msg += f"📊 <b>Quota di Riferimento</b>: @{q_scelta}\n"
    msg += f"📈 <b>Probabilità Reale (35gg)</b>: {round(p_win * 100, 1)}%\n"
    msg += f"💰 <b>Stake Kelly Protetto</b>: {stake_kelly}€\n\n"
    msg += "<b>#ModelloBeta #StatisticaReale #SmartBankroll</b>"

    try:
        requests.post(f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage", json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "HTML"}, timeout=10)
    except Exception as e:
        print(f"Errore Telegram Beta: {e}")

if __name__ == "__main__":
    esegui_beta()
