import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime

st.set_page_config(
    page_title="Buscador de papa para MENI - El Mercurio (Emol)",
    page_icon="🥔",
    layout="wide"
)

st.sidebar.title("🧭 Menú de Navegación")
menu = st.sidebar.radio("Ir a:", ["🔍 Buscador de papa para MENI", "📦 Guía para Compartir (Nube)"])

# ---------------------------------------------------------
# SECCIÓN 1: BUSCADOR DE PAPA PARA MENI (EMOL)
# ---------------------------------------------------------
if menu == "🔍 Buscador de papa para MENI":
    st.title("🥔 Buscador de papa para MENI - El Mercurio / Emol (2015-Actualidad)")
    st.markdown("Busca noticias con enlaces directos en el archivo histórico y actual de **El Mercurio**.")

    st.sidebar.header("🔍 Parámetros de Búsqueda")
    keyword_emol = st.sidebar.text_input("Palabra clave:", value="femicidio")
    year_emol = st.sidebar.selectbox("Filtrar por Año exacto:", list(range(2026, 2014, -1)), key="y_emol")
    
    use_exact_date = st.sidebar.checkbox("Buscar en un día específico", key="chk_emol")
    exact_date = st.sidebar.date_input("Selecciona fecha exacta", value=datetime(2023, 3, 8), key="date_emol")

    btn_emol = st.sidebar.button("🔎 Buscar en El Mercurio", type="primary", use_container_width=True)

    @st.cache_data(ttl=3600)
    def search_emol(kw, yr, dt, use_dt):
        if use_dt:
            d_str = dt.strftime("%Y-%m-%d")
            n_str = (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            query = f"site:emol.com {kw} after:{d_str} before:{n_str}"
        else:
            query = f"site:emol.com {kw} after:{yr}-01-01 before:{yr}-12-31"

        rss = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=es-419&gl=CL&ceid=CL:es-419"
        try:
            resp = requests.get(rss, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.content, 'xml')
                items = soup.find_all('item')
                res = []
                for it in items:
                    title = it.title.text.replace(" - Emol", "").strip() if it.title else "Sin título"
                    link = it.link.text if it.link else "#"
                    date = it.pubDate.text if it.pubDate else "Fecha no disponible"
                    res.append({"Fecha": date, "Medio": "El Mercurio (Emol)", "Titular": title, "Enlace Directo": link})
                return pd.DataFrame(res)
        except Exception:
            pass
        return pd.DataFrame()

    if "df_emol" not in st.session_state:
        st.session_state.df_emol = pd.DataFrame()

    if btn_emol:
        with st.spinner("Consultando El Mercurio..."):
            st.session_state.df_emol = search_emol(keyword_emol, year_emol, exact_date, use_exact_date)

    df_res_emol = st.session_state.df_emol
    
    col1, col2 = st.columns(2)
    col1.metric("Resultados Verificados", len(df_res_emol))
    col2.metric("Fuente", "El Mercurio (Emol)")

    st.divider()
    st.subheader("📋 Tabla de Resultados Tabulados")

    if df_res_emol.empty:
        st.info("💡 Haz clic en **'Buscar en El Mercurio'** en el menú lateral para generar la tabla.")
    else:
        st.dataframe(df_res_emol, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia")}, use_container_width=True)
        st.download_button("📥 Descargar Resultados en CSV", df_res_emol.to_csv(index=False).encode('utf-8-sig'), "emol_resultados.csv", "text/csv", use_container_width=True)

# ---------------------------------------------------------
# SECCIÓN 2: GUÍA PARA COMPARTIR EN NUBE
# ---------------------------------------------------------
elif menu == "📦 Guía para Compartir (Nube)":
    st.title("📦 Guía de Despliegue en la Nube (Streamlit Cloud)")
    st.markdown("""
Sigue estos simples pasos para publicar tu aplicación web de investigación de forma gratuita y poder abrirla en cualquier PC, Tablet o Smartphone con un enlace web permanente (`https://tu-app.streamlit.app`).

### Paso 1: Subir archivos a GitHub
1. Crea una cuenta gratuita en [GitHub](https://github.com/).
2. Crea un nuevo repositorio público llamado `investigacion-prensa`.
3. Sube a ese repositorio los dos archivos que están en tu carpeta:
   - `app_investigacion.py`
   - `requirements.txt`

### Paso 2: Conectar con Streamlit Community Cloud
1. Entra a [share.streamlit.io](https://share.streamlit.io/) e inicia sesión con tu cuenta de GitHub.
2. Haz clic en el botón **"New app"** (Nueva aplicación).
3. Selecciona tu repositorio (`investigacion-prensa`), la rama (`main` o `master`) y el archivo principal (`app_investigacion.py`).
4. Haz clic en **"Deploy!"**.

¡Listo! En menos de un minuto tu aplicación estará en línea y podrás compartir el enlace con cualquier persona o abrirla desde tu tablet.
""")
