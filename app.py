import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
import requests
import plotly.express as px
from streamlit_autorefresh import st_autorefresh
from datetime import datetime
import openmeteo_requests
import requests_cache
from retry_requests import retry
import os
from dotenv import load_dotenv

# --- CARREGAR VARIÁVEIS DE AMBIENTE ---
load_dotenv()
OPENWEATHER_KEY = os.getenv("OPENWEATHER_KEY")

# --- CONFIGURAÇÕES ---
st.set_page_config(page_title="Mapa de Chuva JP", layout="wide")

# Refresh a cada 1 minuto
st_autorefresh(interval=60 * 1000, key="datarefresh")

# Setup Open-Meteo
cache_session = requests_cache.CachedSession('.cache', expire_after=600)
retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
openmeteo = openmeteo_requests.Client(session=retry_session)

# --- DATABASE COM COORDENADAS ---
dados_bairros = {
    'Bairro': [
        'Centro (Lagoa)', 'Torre (Beira Rio)', 'Manaíra (Retão)', 'Bessa (Pq. Parahyba)', 
        'Tambaú (Busto)', 'Agua Fria/José Americo', 'Bancários (Principal)', 'Mangabeira (Mercado)', 
        'Mangabeira (Shooping)', 'Geisel (Central)', 'Valentina (Vila Olímpica)', 'Altiplano',
        'Cruz das Armas', 'Jaguaribe', 'Cristo', 'Mandacaru', 'Cuia', 'Bairro dos Estados'
    ],
    'Lat': [
        -7.119590, -7.125480, -7.097876, -7.077114, -7.119348, -7.167077, -7.149796, -7.172262, 
        -7.163236, -7.179868, -7.199259, -7.134317, -7.149415, -7.134127, -7.160533, -7.102584,
        -7.187320, -7.119726
    ],
    'Lon': [
        -34.880052, -34.836509, -34.844263, -34.842847, -34.823749, -34.859040, -34.841505, -34.839695, 
        -34.830623, -34.869361, -34.853673, -34.823135, -34.893562, -34.874878, -34.871125, -34.862938,
        -34.855703, -34.854653
    ]
}
df_base = pd.DataFrame(dados_bairros)

# --- BUSCA DE DADOS (HÍBRIDA) ---
@st.cache_data(ttl=60)
def buscar_dados(df):
    chuva_agora = []
    acumulado_dia = []
    
    # Verifica se a chave foi carregada corretamente
    if not OPENWEATHER_KEY:
        st.error("Chave de API não encontrada! Verifique o arquivo .env")
        return [0]*len(df), [0]*len(df), "Erro"

    for _, row in df.iterrows():
        # OpenWeather (Agora)
        try:
            url_ow = f"https://api.openweathermap.org/data/2.5/weather?lat={row['Lat']}&lon={row['Lon']}&appid={OPENWEATHER_KEY}&units=metric"
            res_ow = requests.get(url_ow).json()
            chuva_agora.append(res_ow.get('rain', {}).get('1h', 0))
        except:
            chuva_agora.append(0)

        # Open-Meteo (Acumulado)
        try:
            params = {"latitude": row['Lat'], "longitude": row['Lon'], "daily": "rain_sum", "timezone": "America/Sao_Paulo", "forecast_days": 1}
            responses = openmeteo.weather_api("https://api.open-meteo.com/v1/forecast", params=params)
            acumulado_dia.append(responses[0].Daily().Variables(0).ValuesAsNumpy()[0])
        except:
            acumulado_dia.append(0)
            
    return chuva_agora, acumulado_dia, datetime.now().strftime("%H:%M:%S")

# --- PROCESSAMENTO ---
df_base['Agora'], df_base['Hoje'], ultima_leitura = buscar_dados(df_base)

# --- INTERFACE ---
st.title("🗺️⛈️ Monitor de Chuva nos Bairros de João Pessoa")
st.write(f"**Mapa Detalhado (OpenStreetMap) | Atualizado às:** `{ultima_leitura}`")

# Gráfico
st.caption("Quanto mais escura a barra, maior o volume acumulado (mm) no bairro hoje.")
fig = px.bar(df_base.sort_values('Hoje', ascending=False), x='Bairro', y='Hoje', 
             title="Volume Acumulado Hoje (mm)", color='Hoje', color_continuous_scale='Blues')
st.plotly_chart(fig, use_container_width=True)

# Legenda
st.markdown("### 🏷️ Como entender o mapa")
c_leg1, c_leg2, c_leg3 = st.columns(3)
c_leg1.markdown("🔵 **Azul:** Sem chuva registrada.")
c_leg2.markdown("🟠 **Laranja:** Acumulado relevante hoje (> 2mm).")
c_leg3.markdown("🔴 **Vermelho:** Chovendo no momento.")

# Mapa
st.subheader("📍 Localização Exata")
m = folium.Map(location=[-7.119, -34.845], zoom_start=13, tiles="OpenStreetMap")

for _, row in df_base.iterrows():
    cor = "red" if row['Agora'] > 0 else ("orange" if row['Hoje'] > 2 else "blue")
    folium.CircleMarker(
        location=[row['Lat'], row['Lon']],
        radius=8 + (row['Hoje'] * 2),
        color=cor,
        fill=True,
        fill_opacity=0.7,
        popup=f"<b>{row['Bairro']}</b><br>Acumulado: {row['Hoje']:.1f}mm<br>Chuva agora: {row['Agora']}mm"
    ).add_to(m)

st_folium(m, width=1200, height=600)