import requests
import json
import os
import statistics
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

campionati = [
    'soccer_italy_serie_a',
    'soccer_uefa_champs_league',
    'soccer_uefa_europa_league',
    'soccer_uefa_nations_league'
]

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

def power_devig(quote):
    """Rimuove l'aggio con metodo Power (corregge il bias sui favoriti)"""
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

def esegui_analista():
    fuso_italia = ZoneInfo("Europe/Rome")
    oggi = datetime.now(fuso_italia)
    inizio_finestra = oggi + timedelta(minutes=30)
    limite_temporale = oggi + timedelta(days=3)

    risultati_analisi = []
    storico_squadre = {}

    for camp in campionati:
        url_template = f"https://api.the-odds-api.com/v4/sports/{camp}/odds/?apiKey=API_KEY_SEGRETA&regions=eu,uk&markets=h2h"
        partite = esegui_richiesta_api(url_template)
        if not partite:
            continue

        for p in partite:
            data_ita = datetime.strptime(p['commence_time'], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(fuso_italia)
            if data_ita < inizio_finestra or data_ita > limite_temporale:
                continue

            casa_orig, trasf_orig = p['home_team'], p['away_team']
            casa_ita, trasf_ita = traduci_squadra(casa_orig), traduci_squadra(trasf_orig)

            pinnacle_q = None
            q1_list, qx_list, q2_list = [], [], []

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
                                pinnacle_q = (q1, qx, q2)
                            q1_list.append(q1)
                            qx_list.append(qx)
                            q2_list.append(q2)

            fonte_sharp = False
            if pinnacle_q:
                probs = power_devig(list(pinnacle_q))
                fonte_sharp = True
            elif len(q1_list) >= 3:
                probs = power_devig([statistics.median(q1_list), statistics.median(qx_list), statistics.median(q2_list)])
            else:
                continue

            if not probs:
                continue

            prob_1, prob_x, prob_2 = probs[0], probs[1], probs[2]

            storico_squadre[casa_ita] = {"prob_stimata": round(prob_1 * 100, 1), "ultimo_match": data_ita.strftime("%d/%m %H:%M")}
            storico_squadre[trasf_ita] = {"prob_stimata": round(prob_2 * 100, 1), "ultimo_match": data_ita.strftime("%d/%m %H:%M")}

            # Sceglie il lato favorito con probabilità reale nel range operativo (45% - 72%)
            if prob_1 >= prob_2 and 0.45 <= prob_1 <= 0.72:
                consiglio = f"Vittoria {casa_ita}"
                prob_scelta = prob_1
            elif prob_2 > prob_1 and 0.45 <= prob_2 <= 0.72:
                consiglio = f"Vittoria {trasf_ita}"
                prob_scelta = prob_2
            else:
                continue

            risultati_analisi.append({
                "id_partita": p['id'],
                "data": data_ita.strftime("%d/%m %H:%M"),
                "match": f"{casa_ita} - {trasf_ita}",
                "consiglio_algoritmo": consiglio,
                "probabilita_reale": round(prob_scelta * 100, 2),
                "quota_equa": round(1.0 / prob_scelta, 3),
                "prob_casa": round(prob_1, 4),
                "prob_trasferta": round(prob_2, 4),
                "fonte_sharp": fonte_sharp,
                "lega": camp
            })

    with open('database_analisi.json', 'w', encoding='utf-8') as f:
        json.dump({"ultimo_aggiornamento": oggi.strftime("%d/%m/%Y %H:%M"), "analisi": risultati_analisi}, f, indent=4, ensure_ascii=False)

    with open('database_squadre.json', 'w', encoding='utf-8') as fs:
        json.dump({"ultimo_aggiornamento": oggi.strftime("%d/%m/%Y %H:%M"), "squadre": storico_squadre}, fs, indent=4, ensure_ascii=False)

    print(f"Omega Analista Sharp completato: {len(risultati_analisi)} match analizzati (Serie A + UEFA).")

if __name__ == "__main__":
    esegui_analista()
