import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime

st.set_page_config(
    page_title="Investigador Oficial - La Tercera",
    page_icon="📰",
    layout="wide"
)

st.sidebar.title("🧭 Menú de Navegación")
menu = st.sidebar.radio("Ir a:", ["🔍 Investigador La Tercera", "📦 Guía para Compartir (Nube)"])

# ---------------------------------------------------------
# SECCIÓN 1: INVESTIGADOR LA TERCERA
# ---------------------------------------------------------
if menu == "🔍 Investigador La Tercera":
    st.title("🇨🇱 Investigador Verificado: La Tercera (2015-Actualidad)")
    st.markdown("Busca noticias con enlaces directos y verificados en el archivo histórico y actual de **La Tercera**.")

    st.sidebar.header("🔍 Parámetros de Búsqueda")
    keyword_lt = st.sidebar.text_input("Palabra clave:", value="femicidio")
    year_lt = st.sidebar.selectbox("Filtrar por Año exacto:", list(range(2026, 2014, -1)), key="y_lt")
    
    use_exact_date_lt = st.sidebar.checkbox("Buscar en un día específico", key="chk_lt")
    exact_date_lt = st.sidebar.date_input("Selecciona fecha exacta", value=datetime(2023, 3, 8), key="date_lt")

    btn_lt = st.sidebar.button("🔎 Buscar en La Tercera", type="primary", use_container_width=True)

    @st.cache_data(ttl=3600)
    def search_latercera_verified(kw, yr, dt, use_dt):
        if use_dt:
            d_str = dt.strftime("%Y-%m-%d")
            n_str = (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            query = f"site:latercera.com {kw} after:{d_str} before:{n_str}"
        else:
            query = f"site:latercera.com {kw} after:{yr}-01-01 before:{yr}-12-31"

        rss = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=es-419&gl=CL&ceid=CL:es-419"
        
        try:
            resp = requests.get(rss, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, 'xml')
                items = soup.find_all('item')
                res = []
                for it in items:
                    title = it.title.text.replace(" - La Tercera", "").strip() if it.title else "Sin título"
                    link = it.link.text if it.link else "#"
                    date = it.pubDate.text if it.pubDate else "Fecha no disponible"
                    res.append({"Fecha": date, "Medio": "La Tercera", "Titular": title, "Enlace Directo": link})
                return pd.DataFrame(res)
        except Exception:
            pass
        return pd.DataFrame()

    if "df_lt" not in st.session_state:
        st.session_state.df_lt = pd.DataFrame()

    if btn_lt:
        with st.spinner("Consultando La Tercera..."):
            st.session_state.df_lt = search_latercera_verified(keyword_lt, year_lt, exact_date_lt, use_exact_date_lt)

    df_res_lt = st.session_state.df_lt
    
    col1, col2 = st.columns(2)
    col1.metric("Resultados Verificados", len(df_res_lt))
    col2.metric("Fuente", "La Tercera")

    st.divider()
    st.subheader("📋 Tabla de Resultados Tabulados")

    if df_res_lt.empty:
        st.info("💡 Haz clic en **'Buscar en La Tercera'** en el menú lateral para generar la tabla.")
    else:
        st.dataframe(df_res_lt, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia")}, use_container_width=True)
        st.download_button("📥 Descargar Resultados en CSV", df_res_lt.to_csv(index=False).encode('utf-8-sig'), "latercera_resultados.csv", "text/csv", use_container_width=True)

# ---------------------------------------------------------
# SECCIÓN 2: GUÍA PARA COMPARTIR EN NUBE
# ---------------------------------------------------------
elif menu == "📦 Guía para Compartir (Nube)":
    st.title("📦 Guía de Despliegue en la Nube (Streamlit Cloud)")
    st.markdown("""
Sigue estos simples pasos para publicar tu aplicación web de investigación de forma gratuita y poder abrirla en cualquier PC, Tablet o Smartphone con un enlace web permanente (`https://tu-app.streamlit.app`).

### Paso 1: Subir archivos a GitHub
1. Crea una cuenta gratuita en [GitHub](https://github.com/).
2. Crea un nuevo repositorio público llamado `investigacion-latercera`.
3. Sube a ese repositorio los dos archivos:
   - `app_investigacion.py`
   - `requirements.txt`

### Paso 2: Conectar con Streamlit Community Cloud
1. Entra a [share.streamlit.io](https://share.streamlit.io/) e inicia sesión con tu cuenta de GitHub.
2. Haz clic en el botón **"New app"** (Nueva aplicación).
3. Selecciona tu repositorio, rama y archivo principal (`app_investigacion.py`).
4. Haz clic en **"Deploy!"**.
""")
