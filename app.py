import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(page_title="Симулятор трейдера", page_icon="📈", layout="centered")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;800&display=swap');
html, body, .stApp, h1, h2, h3, p, label, button {font-family:'Manrope',sans-serif;}
.block-container {max-width:820px; padding:4rem 1.25rem;}
h1 {font-size:clamp(2rem,8vw,3.4rem)!important; line-height:1.1!important; letter-spacing:-.02em;}
h2, h3 {margin-top:1.5rem!important;}
p {line-height:1.65;}
.card {background:#172740; border:1px solid #273B5C; border-radius:16px; padding:1rem 1.2rem; margin-bottom:.8rem; transition:transform .25s, border-color .25s;}
.card:hover {transform:translateY(-4px); border-color:#FFC857;}
.big {display:block; font-size:1.7rem; font-weight:800;}
.muted {color:#9FB0C7;}
.good {color:#3DDC97;} .bad {color:#FF6B6B;}
.stButton button {width:100%; background:#FFC857; color:#0F1B2D; border:0; border-radius:12px; padding:.8rem; transition:transform .2s, box-shadow .2s;}
.stButton button p {font-weight:800;}
.stButton button:hover {transform:translateY(-2px); box-shadow:0 8px 24px #FFC85755; color:#0F1B2D;}
@media (prefers-reduced-motion:reduce) {* {transition:none!important;}}
</style>""", unsafe_allow_html=True)

def card(title, value, note="", color=""):
    st.markdown(f'<div class="card"><span class="muted">{title}</span><span class="big {color}">{value}</span><span class="muted">{note}</span></div>', unsafe_allow_html=True)

def money(x):
    return f"${x:,.0f}".replace(",", " ")

@st.cache_data(ttl=3600, show_spinner=False)
def load(ticker):
    data = yf.download(ticker, period="2y", progress=False)
    if data.empty:
        raise ValueError("нет данных")
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    return data[["Close"]].dropna()

st.title("Симулятор трейдера")
st.write("Что было бы, если год назад доверить свои деньги простому роботу? Проверьте без риска: деньги здесь виртуальные.")

with st.expander("Я ничего не понимаю в акциях. Объясните"):
    st.markdown("""
**Акция** — маленький кусочек компании. Если он дорожает и вы его продаёте, вы зарабатываете. Если дешевеет — теряете.

**Средняя цена** сглаживает скачки. *Короткая* (например, за 20 торговых дней) показывает, что происходит сейчас, а *длинная* (за 50) — общее направление.

**Правило робота:**
- короткая средняя поднялась выше длинной — покупаем;
- опустилась ниже — продаём.

Это не нейросеть и не предсказание будущего, а алгоритм «пересечение скользящих средних». Он всегда немного опаздывает, потому что смотрит только в прошлое.
""")

st.subheader("Настройте эксперимент")
names = {"Apple (iPhone)": "AAPL", "Tesla (электромобили)": "TSLA", "Microsoft (Windows)": "MSFT", "Google": "GOOGL"}
company = st.selectbox("Компания", list(names))
start = st.number_input("Сколько виртуальных долларов вложить", 100, 100000, 1000, 100)
short = st.slider("Короткая средняя, дней", 5, 50, 20, help="Чем меньше, тем быстрее робот реагирует")
long = st.slider("Длинная средняя, дней", 20, 200, 50, help="Показывает общее направление цены")
fee = st.slider("Комиссия за каждую покупку или продажу, %", 0.0, 1.0, 0.1, 0.05) / 100

if st.button("Запустить симуляцию"):
    if short >= long:
        st.warning("Сделайте короткую среднюю меньше длинной.")
        st.stop()
    try:
        with st.spinner("Загружаем цены..."):
            data = load(names[company])
    except Exception:
        st.error("Не получилось загрузить цены. Подождите минуту и попробуйте ещё раз.")
        st.stop()

    data["Short"] = data["Close"].rolling(short).mean()
    data["Long"] = data["Close"].rolling(long).mean()
    # Сигнал виден после закрытия дня, поэтому сделка происходит на следующий день
    data["Hold"] = (data["Short"] > data["Long"]).astype(int).shift(1).fillna(0)
    data = data[data.index >= data.index[-1] - pd.DateOffset(years=1)].copy()

    change = data["Hold"].diff()
    change.iloc[0] = data["Hold"].iloc[0]
    ret = data["Close"].pct_change().fillna(0)
    equity = start * ((1 + ret * data["Hold"].shift(1).fillna(0)) * (1 - fee * change.abs())).cumprod()
    final = equity.iloc[-1]
    passive = start * (1 - fee) * data["Close"].iloc[-1] / data["Close"].iloc[0]
    buys, sells = data[change == 1], data[change == -1]

    st.subheader("Что получилось")
    a, b = st.columns(2)
    with a:
        card("Робот: было " + money(start), money(final), f"{final / start - 1:+.1%} за год", "good" if final >= start else "bad")
    with b:
        card("Просто купить и держать", money(passive), f"{passive / start - 1:+.1%} за год", "good" if passive >= start else "bad")

    diff = final - passive
    if diff > 0:
        st.success(f"Робот оказался выгоднее, чем просто держать акцию, на {money(diff)}.")
    else:
        st.info(f"Просто держать акцию было бы не хуже: разница {money(-diff)}. Активная торговля не всегда приносит больше.")

    fig = go.Figure()
    for col, name, color in [("Close", "Цена", "#8AB4FF"), ("Short", "Короткая", "#FFC857"), ("Long", "Длинная", "#C79BFF")]:
        fig.add_scatter(x=data.index, y=data[col], name=name, line=dict(color=color, width=2))
    for points, name, symbol, color in [(buys, "Покупка", "triangle-up", "#3DDC97"), (sells, "Продажа", "triangle-down", "#FF6B6B")]:
        fig.add_scatter(x=points.index, y=points["Close"], name=name, mode="markers", marker=dict(symbol=symbol, size=13, color=color))
    fig.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=0), legend=dict(orientation="h"), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified")
    fig.update_xaxes(fixedrange=True)
    fig.update_yaxes(fixedrange=True, tickprefix="$", gridcolor="#273B5C")
    st.plotly_chart(fig, config={"displayModeBar": False})

    st.subheader("Разбор каждой сделки")
    st.write("Одна сделка здесь — это покупка и следующая за ней продажа.")
    if buys.empty:
        st.info("За этот год робот ни разу не покупал. Попробуйте другие средние.")
    wins = 0
    for i, (date, row) in enumerate(buys.iterrows()):
        closed = i < len(sells)
        end = sells.index[i] if closed else data.index[-1]
        price = data.loc[end, "Close"]
        result = price / row["Close"] * (1 - fee) * (1 - fee if closed else 1) - 1
        wins += result > 0
        verdict = "Удачная" if result > 0 else "Неудачная"
        if not closed:
            verdict = "Ещё открыта, сейчас " + ("в плюсе" if result > 0 else "в минусе")
        card(f"Сделка {i + 1}. {verdict}", f"{result:+.1%}",
             f"Купил {date:%d.%m.%Y} по ${row['Close']:.2f}. {'Продал' if closed else 'Цена на'} {end:%d.%m.%Y}: ${price:.2f}",
             "good" if result > 0 else "bad")
    if len(buys):
        st.write(f"**В плюсе: {wins} из {len(buys)}.** Важно не только число удачных сделок, но и размер прибыли и убытков.")

st.caption("Учебный проект, не инвестиционный совет. Прошлые результаты не гарантируют будущих.")

