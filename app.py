import time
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
st.caption("Prototype V1 • Données publiques Kraken • Simulation uniquement • Aucun ordre réel")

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
        headers={"User-Agent": "CryptoPilotAI-V1/1.0"},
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
    if len(df) > 1:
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
    rs = avg_gain / avg_loss.replace(0, pd.NA)
    df["rsi"] = 100 - (100 / (1 + rs))
    df["vol_avg20"] = df["volume"].rolling(20).mean()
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
        return "CONFIGURATION À ÉTUDIER", "success", " • ".join(reasons)
    if bearish_cross or (not trend_up and pd.notna(rsi) and rsi < 45):
        return "RISQUE DE FAIBLESSE", "error", " • ".join(reasons)
    if pd.notna(rsi) and rsi >= 70:
        return "SURACHAT POSSIBLE", "warning", " • ".join(reasons)
    return "ATTENDRE / SURVEILLER", "secondary", " • ".join(reasons)

if st.button("↻ Actualiser les données maintenant"):
    st.cache_data.clear()
    st.rerun()

st.subheader("Marchés surveillés")
cards = st.columns(2)
results = {}
for idx, (name, pair) in enumerate(PAIRS.items()):
    with cards[idx % 2]:
        st.markdown(f"#### {name} · {pair}")
        try:
            df = add_indicators(fetch_ohlc(pair))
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
            st.line_chart(chart, height=180)
            st.caption(f"Dernière bougie clôturée : {last['time'].strftime('%d/%m/%Y %H:%M UTC')}")
        except Exception as exc:
            st.error(f"Données indisponibles pour {name} : {exc}")

st.divider()
st.subheader("Portefeuille fictif")
total_positions = 0.0
for name, pos in st.session_state.paper_positions.items():
    df = results.get(name)
    if df is not None and not df.empty:
        total_positions += pos["quantity"] * float(df.iloc[-1]["close"])
portfolio_value = st.session_state.paper_cash + total_positions
c1, c2, c3 = st.columns(3)
c1.metric("Solde fictif disponible", f"{st.session_state.paper_cash:.2f} €")
c2.metric("Valeur des positions", f"{total_positions:.2f} €")
c3.metric("Valeur totale estimée", f"{portfolio_value:.2f} €")

st.caption(
    "Le portefeuille démarre à 100 €. La V1 ne crée pas automatiquement de positions : "
    "les signaux servent à observer et à tester avant toute décision."
)

with st.expander("Historique des signaux"):
    signal_rows = []
    for name, df in results.items():
        status, _, reason = classify(df)
        signal_rows.append({"Actif": name, "Signal": status, "Analyse": reason})
    if signal_rows:
        st.dataframe(pd.DataFrame(signal_rows), use_container_width=True, hide_index=True)
    else:
        st.write("Aucun signal disponible pour le moment.")

with st.expander("Limites et précautions importantes"):
    st.markdown("""
- Les signaux reposent sur des règles techniques simples (EMA 9/21, RSI 14 et volume), pas sur une IA prédictive entraînée.
- Une bougie de 5 minutes est utilisée pour l'analyse ; l'actualisation de l'écran se fait toutes les 5 minutes.
- Les données publiques peuvent être retardées, indisponibles ou corrigées.
- Les frais, le spread, la fiscalité et le slippage ne sont pas encore simulés.
- Les performances passées ou les signaux ne prédisent pas les résultats futurs.
- Aucun ordre réel, dépôt, retrait ou accès privé Kraken n'est activé.
- N'ajoute jamais de clé API avec permission de retrait. Cette V1 n'en demande aucune.
""")

st.caption("Source des cours : API publique Spot Kraken. Vérifie toujours les cours et les frais directement sur Kraken avant toute opération.")
