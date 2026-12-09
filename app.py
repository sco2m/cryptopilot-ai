import math
import altair as alt
from datetime import datetime, timezone

import pandas as pd
import requests
import streamlit as st
from streamlit_autorefresh import st_autorefresh

APP_NAME = "CryptoPilot AI"
BASE_URL = "https://api.kraken.com/0/public/OHLC"
PAIRS = {
    "Bitcoin": "XBTEUR",
    "Ethereum": "ETHEUR",
    "Solana": "SOLEUR",
    "XRP": "XRPEUR",
}
STARTING_EUR = 100.0
REFRESH_MS = 5 * 60 * 1000

st.set_page_config(page_title=APP_NAME, page_icon="📈", layout="wide")
st.title("📈 CryptoPilot AI")
st.caption("Prototype V3 • Données publiques Kraken • Simulation uniquement • Aucun ordre réel")

st_autorefresh(interval=REFRESH_MS, key="market_refresh")
if "paper_cash" not in st.session_state:
    st.session_state.paper_cash = STARTING_EUR
if "paper_positions" not in st.session_state:
    st.session_state.paper_positions = {}
if "paper_log" not in st.session_state:
    st.session_state.paper_log = []

st.info(
    "Mode prudent : cette version lit les données publiques de Kraken et produit des signaux indicatifs. "
    "Elle ne se connecte pas à ton compte, ne détient aucune clé API et ne passe aucun ordre."
)

@st.cache_data(ttl=240, show_spinner=False)
def fetch_ohlc(pair: str):
    response = requests.get(
        BASE_URL,
        params={"pair": pair, "interval": 5},
        timeout=15,
        headers={"User-Agent": "CryptoPilotAI-V3/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    if payload.get("error"):
        raise RuntimeError("; ".join(payload["error"]))
    result = payload["result"]
    key = next(k for k in result.keys() if k != "last")
    rows = result[key]
    df = pd.DataFrame(
        rows,
        columns=["time", "open", "high", "low", "close", "vwap", "volume", "count"],
    )
    for col in ["open", "high", "low", "close", "vwap", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["time"] = pd.to_datetime(df["time"], unit="s", utc=True)
    # Kraken includes the currently-forming candle as the final row; exclude it.
    df = df.iloc[:-1].copy()
    return df.dropna().reset_index(drop=True)

def add_indicators(df):
    df = df.copy()
    df["ema9"] = df["close"].ewm(span=9, adjust=False).mean()
    df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()
    delta = df["close"].diff()
    gains = delta.clip(lower=0)
    losses = -delta.clip(upper=0)
    avg_gain = gains.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    avg_loss = losses.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    rs = avg_gain / avg_loss.where(avg_loss != 0)
    df["rsi"] = (100 - (100 / (1 + rs))).mask((avg_loss == 0) & (avg_gain > 0), 100).mask((avg_loss == 0) & (avg_gain == 0), 50)
    df["vol_avg20"] = df["volume"].shift(1).rolling(20).mean()
    df["vol_ratio"] = df["volume"] / df["vol_avg20"]
    return df

def classify(df):
    if len(df) < 40:
        return "DONNÉES INSUFFISANTES", "secondary", "Il faut davantage de bougies clôturées pour calculer les indicateurs."
    last = df.iloc[-1]
    prev = df.iloc[-2]
    reasons = []
    bullish_cross = prev["ema9"] <= prev["ema21"] and last["ema9"] > last["ema21"]
    bearish_cross = prev["ema9"] >= prev["ema21"] and last["ema9"] < last["ema21"]
    trend_up = last["ema9"] > last["ema21"]
    rsi = last["rsi"]
    volume_ok = pd.notna(last["vol_ratio"]) and last["vol_ratio"] >= 1.0

    if bullish_cross:
        reasons.append("croisement haussier EMA 9/21")
    if bearish_cross:
        reasons.append("croisement baissier EMA 9/21")
    if trend_up:
        reasons.append("EMA 9 au-dessus de l'EMA 21")
    else:
        reasons.append("EMA 9 sous l'EMA 21")
    if pd.notna(rsi):
        reasons.append(f"RSI à {rsi:.1f}")
    if volume_ok:
        reasons.append("volume supérieur à sa moyenne récente")

    # Conservative educational rules: signal is a watchlist cue, not an instruction.
    if bullish_cross and 45 <= rsi <= 68 and volume_ok:
        return "ACHAT POTENTIEL À ÉTUDIER", "success", " • ".join(reasons)
    if bearish_cross or (not trend_up and pd.notna(rsi) and rsi < 45):
        return "VENTE POTENTIELLE / FAIBLESSE", "error", " • ".join(reasons)
    if pd.notna(rsi) and rsi >= 70:
        return "SURACHAT POSSIBLE", "warning", " • ".join(reasons)
    return "ATTENDRE / SURVEILLER", "secondary", " • ".join(reasons)

if st.button("↻ Actualiser les données maintenant"):
    st.cache_data.clear()
    st.rerun()

st.subheader("Classement technique")
ranking_slot = st.empty()
alert_slot = st.empty()
st.subheader("Marchés surveillés")
cards = st.columns(2)
results = {}
for idx, (name, pair) in enumerate(PAIRS.items()):
    with cards[idx % 2]:
        st.markdown(f"#### {name} · {pair}")
        try:
            df = add_indicators(fetch_ohlc(pair))
            if len(df) < 40 or not math.isfinite(float(df.iloc[-1]["close"])) or df.iloc[-1]["close"] <= 0:
                raise ValueError("Historique insuffisant ou prix invalide")
            results[name] = df
            status, color, reason = classify(df)
            last = df.iloc[-1]
            st.metric("Dernier cours clôturé", f"€{last['close']:,.4f}")
            st.metric("RSI (14)", f"{last['rsi']:.1f}" if pd.notna(last["rsi"]) else "—")
            if color == "success":
                st.success(status)
            elif color == "error":
                st.error(status)
            elif color == "warning":
                st.warning(status)
            else:
                st.info(status)
            st.caption(reason)
            chart = df.tail(100).set_index("time")[["close", "ema9", "ema21"]]
            long = chart.reset_index().melt(id_vars="time", var_name="Indicateur", value_name="Prix")
            st.altair_chart(alt.Chart(long).mark_line().encode(x="time:T", y=alt.Y("Prix:Q", scale=alt.Scale(zero=False)), color="Indicateur:N", tooltip=[alt.Tooltip("time:T"), "Indicateur:N", alt.Tooltip("Prix:Q", format=".4f")]).properties(height=200), use_container_width=True)
            st.caption(f"Dernière bougie clôturée : {last['time'].strftime('%d/%m/%Y %H:%M UTC')}")
        except Exception as exc:
            st.error(f"Données indisponibles pour {name} : {exc}")

ranking = []
alerts = []
for n, d in results.items():
    last = d.iloc[-1]
    age = (datetime.now(timezone.utc)-last['time'].to_pydatetime()).total_seconds()
    if not 0 <= age <= 900 or not math.isfinite(float(last['rsi'])):
        continue
    status, _, _ = classify(d)
    score = 0
    score += 40 if last['ema9'] > last['ema21'] else 0
    score += 30 if 45 <= last['rsi'] <= 68 else 0
    score += 20 if last['vol_ratio'] >= 1 else 0
    score += 10 if last['close'] > last['ema9'] else 0
    ranking.append({'Crypto':n,'Score technique / 100':score,'Signal':status})
    if status.startswith(('ACHAT','VENTE')):
        alerts.append(f'{n} : {status}')
if ranking:
    ranking_slot.dataframe(pd.DataFrame(ranking).sort_values('Score technique / 100',ascending=False),hide_index=True)
else:
    ranking_slot.warning('Aucune donnée récente exploitable pour le classement.')
if alerts:
    alert_slot.info('Alertes dans l’application : ' + ' | '.join(alerts))
else:
    alert_slot.caption('Aucun signal achat/vente récent.')
st.caption('Score heuristique : tendance 40, RSI 30, volume 20, cours au-dessus EMA9 10. Ce score ne représente pas une probabilité de gain.')
st.divider()
st.subheader('Portefeuille fictif — 100 € au départ')
st.caption('Simulation manuelle au dernier cours clôturé. Frais hypothétiques de 0,40 % par transaction, sans spread ni glissement. Historique limité à cette session : fermer ou recharger la page peut le perdre.')
FEE = 0.004
cash = st.session_state.paper_cash
positions = st.session_state.paper_positions
log = st.session_state.paper_log
prices = {n: float(d.iloc[-1]['close']) for n,d in results.items()}
fresh = {n for n,d in results.items() if 0 <= (datetime.now(timezone.utc)-d.iloc[-1]['time'].to_pydatetime()).total_seconds() <= 900}
complete = all(n in prices for n in positions)
value = cash + sum(p['qty']*prices[n]*(1-FEE) for n,p in positions.items() if n in prices)
st.metric('Liquidités', f'{cash:.2f} €')
st.metric('Valeur nette estimée après frais de sortie', f'{value:.2f} €' if complete else 'Indisponible', delta=f'{value-STARTING_EUR:+.2f} €' if complete else None)
if results:
    name = st.selectbox('Cryptomonnaie à simuler', list(results))
    price = prices[name]
    pos = positions.get(name)
    amount = st.number_input('Budget fictif, frais inclus (€)', min_value=1.0, value=10.0, step=1.0)
    stop = st.number_input('Seuil de perte illustratif (%)', min_value=0.1, max_value=99.0, value=2.0)
    target = st.number_input('Objectif illustratif (%)', min_value=0.1, max_value=1000.0, value=4.0)
    st.caption('Seuils enregistrés lors de chaque achat (le dernier achat remplace les seuils de la position). Non optimisés, sans exécution automatique.')
    if name not in fresh:
        st.warning('Cours trop ancien : transactions fictives bloquées.')
    if st.button('Simuler un achat', disabled=name not in fresh or amount > cash):
        qty = amount / (1+FEE) / price
        old = positions.get(name, {'qty':0., 'cost':0.})
        positions[name] = {'qty':old['qty']+qty, 'cost':old['cost']+amount, 'stop':stop, 'target':target}
        st.session_state.paper_cash -= amount
        log.append({'Date UTC':datetime.now(timezone.utc).isoformat(timespec='seconds'), 'Actif':name,'Action':'Achat','Montant net (€)':-amount,'Frais (€)':amount*FEE/(1+FEE),'Résultat réalisé (€)':None})
        st.rerun()
    if st.button('Simuler la vente totale', disabled=not pos or name not in fresh):
        gross = pos['qty']*price
        net = gross*(1-FEE)
        st.session_state.paper_cash += net
        log.append({'Date UTC':datetime.now(timezone.utc).isoformat(timespec='seconds'),'Actif':name,'Action':'Vente','Montant net (€)':net,'Frais (€)':gross*FEE,'Résultat réalisé (€)':net-pos['cost']})
        del positions[name]
        st.rerun()
    if pos:
        stop = pos.get('stop', stop)
        target = pos.get('target', target)
        basis = pos['cost']/pos['qty']/(1-FEE)
        st.write(f'Prix de revient avec frais aller-retour : {basis:.4f} €')
        st.write(f'Seuil indicatif : {basis*(1-stop/100):.4f} € | Objectif : {basis*(1+target/100):.4f} €')
        if price <= basis*(1-stop/100): st.warning('Seuil de perte indicatif atteint.')
        elif price >= basis*(1+target/100): st.info('Objectif indicatif atteint.')
for n,p in positions.items():
    st.write(f"{n} : {p['qty']:.8f} unités — coût {p['cost']:.2f} €")
    if n in prices:
        pnl = p['qty']*prices[n]*(1-FEE)-p['cost']
        st.write(f"Résultat latent net estimé : {pnl:+.2f} €")
        pct = 100*pnl/p['cost']
        if n not in fresh: st.warning(f'{n} : cours ancien, seuil non vérifiable.')
        elif pct <= -p.get('stop',2): st.warning(f'{n} : seuil de perte atteint ({pct:.2f} %). Aucune vente automatique.')
        elif pct >= p.get('target',4): st.info(f'{n} : objectif atteint ({pct:.2f} %). Aucune vente automatique.')
if log:
    history = pd.DataFrame(log)
    st.dataframe(history, hide_index=True)
    st.download_button('Exporter mon historique CSV', history.to_csv(index=False).encode('utf-8-sig'), 'historique_cryptopilot.csv', 'text/csv')
else: st.caption('Aucune transaction fictive pour le moment.')
st.caption('Actualisation toutes les 5 minutes pendant une session active. Pas de notifications ni de surveillance garantie en arrière-plan. Signaux techniques non validés par backtest.')

st.divider()
st.subheader("🔔 Notifications Telegram")

if st.button("Envoyer une notification test"):
    try:
        token = st.secrets["TELEGRAM_BOT_TOKEN"]
        chat_id = st.secrets["TELEGRAM_CHAT_ID"]

        response = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": "🚀 CryptoPilot AI : notification test réussie !"
            },
            timeout=10
        )

        if response.ok:
            st.success("Notification envoyée !")
        else:
            st.error("Échec de l'envoi Telegram.")
    except Exception:
        st.error("Vérifie la configuration Telegram.")
