import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime
import io
import openpyxl

st.set_page_config(
    page_title="Investigador Prensa Chile - Emol & La Tercera",
    page_icon="🇨🇱",
    layout="wide"
)

st.sidebar.title("🧭 Menú de Navegación")
menu = st.sidebar.radio("Ir a:", [
    "🥔 Buscador Emol (El Mercurio)",
    "📰 Buscador La Tercera (2015-Actualidad)",
    "🕐 Últimas Noticias La Tercera",
    "📦 Guía para Compartir (Nube)"
])

# ---------- Helpers ----------
def to_excel(df: pd.DataFrame, sheet: str):
    output = io.BytesIO()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet[:31]
    ws.column_dimensions["A"].width = 22
    ws.column_dimensions["B"].width = 24
    ws.column_dimensions["C"].width = 85
    ws.column_dimensions["D"].width = 18
    headers = list(df.columns)
    ws.append(headers)
    for cell in ws[1]:
        cell.font = openpyxl.styles.Font(bold=True, color="FFFFFF")
        cell.fill = openpyxl.styles.PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")
    for _, row in df.iterrows():
        url = str(row.get("Enlace Directo", ""))
        vals = []
        for h in headers:
            if h == "Enlace Directo":
                vals.append("Abrir Enlace")
            else:
                vals.append(str(row.get(h, "")))
        ws.append(vals)
        if url and url != "#":
            cell = ws.cell(row=ws.max_row, column=headers.index("Enlace Directo")+1)
            cell.hyperlink = url
            cell.font = openpyxl.styles.Font(color="0000FF", underline="single")
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    wb.save(output)
    return output.getvalue()

@st.cache_data(ttl=3600, show_spinner=False)
def search_google_news(site: str, kw: str, yr: int, use_dt: bool, dt_str: str):
    if use_dt and dt_str:
        dt = datetime.strptime(dt_str, "%Y-%m-%d")
        d_str = dt.strftime("%Y-%m-%d")
        n_str = (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        query = f"site:{site} {kw} after:{d_str} before:{n_str}"
    else:
        query = f"site:{site} {kw} after:{yr}-01-01 before:{yr}-12-31"
    rss = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=es-419&gl=CL&ceid=CL:es-419"
    try:
        resp = requests.get(rss, headers={'User-Agent': 'Mozilla/5.0'}, timeout=12)
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}"
        soup = BeautifulSoup(resp.content, 'xml')
        items = soup.find_all('item')
        res = []
        for it in items:
            title = it.title.text.strip() if it.title else "Sin título"
            # limpiar sufijo
            for suf in [" - La Tercera", " - Emol", " - BioBioChile", " - Cooperativa"]:
                if title.endswith(suf):
                    title = title[:-len(suf)].strip()
            link = it.link.text.strip() if it.link else "#"
            pub = it.pubDate.text.strip() if it.pubDate else "Fecha no disponible"
            try:
                fecha = pd.to_datetime(pub).strftime("%Y-%m-%d %H:%M")
            except Exception:
                fecha = pub
            res.append({"Fecha": fecha, "Medio": site, "Titular": title, "Enlace Directo": link})
        df = pd.DataFrame(res)
        # normalizar nombre medio
        df["Medio"] = df["Medio"].replace({"emol.com": "El Mercurio (Emol)", "latercera.com": "La Tercera"})
        return df, None
    except Exception as e:
        return pd.DataFrame(), str(e)

@st.cache_data(ttl=600, show_spinner=False)
def fetch_ultimas_latercera():
    """RSS oficial La Tercera - actualización cada 10 min."""
    urls = ["https://www.latercera.com/arcio/rss/", "https://www.latercera.com/rss"]
    for url in urls:
        try:
            r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=12)
            if r.status_code == 200:
                soup = BeautifulSoup(r.content, 'xml')
                items = soup.find_all('item')
                rows = []
                for it in items:
                    title = it.title.text.strip() if it.title else "Sin título"
                    link = it.link.text.strip() if it.link else "#"
                    pub = it.pubDate.text.strip() if it.pubDate else ""
                    try:
                        fecha = pd.to_datetime(pub).strftime("%Y-%m-%d %H:%M")
                    except Exception:
                        fecha = pub
                    cats = [c.text.strip() for c in it.find_all('category')]
                    cat = cats[0] if cats else "General"
                    rows.append({"Fecha": fecha, "Categoría": cat, "Titular": title, "Enlace Directo": link, "Categorias_raw": ", ".join(cats)})
                df = pd.DataFrame(rows)
                return df, None, url
        except Exception as e:
            continue
    return pd.DataFrame(), "No se pudo conectar al RSS oficial", ""

# ---------------------------------------------------------
# SECCIÓN 1: BUSCADOR EMOL
# ---------------------------------------------------------
if menu == "🥔 Buscador Emol (El Mercurio)":
    st.title("🥔 Buscador de papa para MENI - El Mercurio / Emol (2015-Actualidad)")
    st.markdown("Busca noticias con enlaces directos en el archivo histórico y actual de **El Mercurio**.")
    st.sidebar.header("🔍 Parámetros Emol")
    keyword_emol = st.sidebar.text_input("Palabra clave:", value="femicidio", key="kw_emol")
    year_emol = st.sidebar.selectbox("Filtrar por Año exacto:", list(range(2026, 2014, -1)), key="y_emol")
    use_exact_date = st.sidebar.checkbox("Buscar en un día específico", key="chk_emol")
    exact_date = st.sidebar.date_input("Selecciona fecha exacta", value=datetime(2023, 3, 8), key="date_emol")
    btn_emol = st.sidebar.button("🔎 Buscar en El Mercurio", type="primary", use_container_width=True)
    if "df_emol" not in st.session_state:
        st.session_state.df_emol = pd.DataFrame()
    if btn_emol:
        with st.spinner("Consultando El Mercurio..."):
            df, err = search_google_news("emol.com", keyword_emol.strip(), year_emol, use_exact_date, exact_date.strftime("%Y-%m-%d") if use_exact_date else "")
            if err:
                st.error(f"Error: {err}")
            st.session_state.df_emol = df
    df_res_emol = st.session_state.df_emol
    col1, col2 = st.columns(2)
    col1.metric("Resultados Verificados", len(df_res_emol))
    col2.metric("Fuente", "El Mercurio (Emol)")
    st.divider()
    st.subheader("📋 Tabla de Resultados Tabulados")
    if df_res_emol.empty:
        st.info("💡 Haz clic en **'Buscar en El Mercurio'** para generar la tabla.")
    else:
        st.dataframe(df_res_emol, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")}, use_container_width=True, hide_index=True)
        try:
            xlsx = to_excel(df_res_emol, "Resultados Emol")
            st.download_button("📥 Descargar Excel (hipervínculos)", data=xlsx, file_name="emol_resultados.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, type="primary")
            st.download_button("⬇️ CSV respaldo", data=df_res_emol.to_csv(index=False, encoding="utf-8-sig"), file_name="emol_resultados.csv", mime="text/csv", use_container_width=True)
        except Exception as e:
            st.error(f"Error Excel: {e}")

# ---------------------------------------------------------
# SECCIÓN 2: BUSCADOR LA TERCERA HISTÓRICO
# ---------------------------------------------------------
elif menu == "📰 Buscador La Tercera (2015-Actualidad)":
    st.title("📰 Investigador La Tercera — Histórico (2015-Actualidad)")
    st.markdown("Busca con el **mismo motor** que Emol (Google News RSS → `site:latercera.com`) + cache 1h + Excel con hipervínculos. Mismos filtros por año/día.")
    st.sidebar.header("🔍 Parámetros La Tercera")
    keyword_lt = st.sidebar.text_input("Palabra clave:", value="femicidio", key="kw_lt")
    year_lt = st.sidebar.selectbox("Filtrar por Año exacto:", list(range(2026, 2014, -1)), key="y_lt2")
    use_exact_lt = st.sidebar.checkbox("Buscar en un día específico", key="chk_lt2")
    exact_date_lt = st.sidebar.date_input("Selecciona fecha exacta", value=datetime(2023, 3, 8), key="date_lt2")
    btn_lt = st.sidebar.button("🔎 Buscar en La Tercera", type="primary", use_container_width=True)
    if "df_lt" not in st.session_state:
        st.session_state.df_lt = pd.DataFrame()
    if btn_lt:
        if not keyword_lt.strip():
            st.sidebar.warning("Ingresa palabra clave.")
        else:
            with st.spinner("Consultando La Tercera (histórico)..."):
                df, err = search_google_news("latercera.com", keyword_lt.strip(), year_lt, use_exact_lt, exact_date_lt.strftime("%Y-%m-%d") if use_exact_lt else "")
                if err:
                    st.error(f"Error: {err}")
                st.session_state.df_lt = df
    df_res_lt = st.session_state.df_lt
    c1, c2 = st.columns(2)
    c1.metric("Resultados Verificados", len(df_res_lt))
    c2.metric("Fuente", "La Tercera")
    st.caption(f"Query: `site:latercera.com {keyword_lt} after:{year_lt}-01-01 before:{year_lt}-12-31` — via news.google.com/rss (hl=es-419, gl=CL)")
    st.divider()
    st.subheader("📋 Tabla La Tercera — Histórico")
    if df_res_lt.empty:
        st.info("💡 Configura palabra/año y presiona **Buscar en La Tercera**.")
    else:
        st.dataframe(df_res_lt, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")}, use_container_width=True, hide_index=True)
        try:
            xlsx = to_excel(df_res_lt, "Resultados La Tercera")
            st.download_button("📥 Descargar Excel La Tercera (hipervínculos)", data=xlsx, file_name=f"latercera_historico_{keyword_lt.strip().replace(' ','_')}_{year_lt}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, type="primary", key="dl_lt_hist")
            st.download_button("⬇️ CSV", data=df_res_lt.to_csv(index=False, encoding="utf-8-sig"), file_name="latercera_historico.csv", mime="text/csv", use_container_width=True, key="csv_lt_hist")
        except Exception as e:
            st.error(f"Error Excel: {e}")

# ---------------------------------------------------------
# SECCIÓN 3: ÚLTIMAS NOTICIAS LA TERCERA (RSS OFICIAL)
# ---------------------------------------------------------
elif menu == "🕐 Últimas Noticias La Tercera":
    st.title("🕐 Últimas Noticias — La Tercera (tiempo real)")
    st.markdown("Fuente directa: **RSS oficial** `latercera.com/arcio/rss/` — se actualiza cada **10 min** (`@st.cache_data(ttl=600)`) sin tocar Google. Filtro por categoría + buscador por palabra clave local.")
    df_ult, err, src = fetch_ultimas_latercera()
    if err:
        st.error(err)
    if df_ult.empty:
        st.warning("Sin datos del RSS oficial en este momento. Intenta recargar en 1 min.")
    else:
        # Controles
        colf1, colf2, colf3 = st.columns([2,2,1])
        categorias = ["Todas"] + sorted(df_ult["Categoría"].dropna().unique().tolist())
        cat_sel = colf1.selectbox("Filtrar por categoría", categorias)
        kw_ult = colf2.text_input("Filtrar por palabra en titular", value="", placeholder="ej: Kast, Milei, Nacional")
        colf3.metric("Total RSS", len(df_ult))
        st.caption(f"Fuente: `{src}` — {len(df_ult)} noticias — categorías: {', '.join(sorted(df_ult['Categoría'].unique())[:8])}…")
        df_show = df_ult.copy()
        if cat_sel != "Todas":
            df_show = df_show[df_show["Categoría"] == cat_sel]
        if kw_ult.strip():
            df_show = df_show[df_show["Titular"].str.contains(kw_ult.strip(), case=False, na=False)]
        st.divider()
        st.subheader(f"📋 Últimas: {len(df_show)} noticias" + (f" — {cat_sel}" if cat_sel!="Todas" else "") + (f" — filtro '{kw_ult}'" if kw_ult else ""))
        # ordenar por fecha desc si parseable
        try:
            df_show["_dt"] = pd.to_datetime(df_show["Fecha"], errors="coerce")
            df_show = df_show.sort_values("_dt", ascending=False).drop(columns=["_dt"])
        except Exception:
            pass
        df_view = df_show[["Fecha", "Categoría", "Titular", "Enlace Directo"]]
        st.dataframe(df_view, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")}, use_container_width=True, hide_index=True)
        c1b, c2b = st.columns(2)
        if st.button("🔄 Refrescar ahora (limpiar cache)", use_container_width=True):
            st.cache_data.clear()
            st.rerun()
        try:
            xlsx = to_excel(df_view, "Ultimas La Tercera")
            st.download_button("📥 Descargar Excel Últimas (hipervínculos)", data=xlsx, file_name="latercera_ultimas_noticias.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, type="primary", key="dl_ult")
            st.download_button("⬇️ CSV Últimas", data=df_view.to_csv(index=False, encoding="utf-8-sig"), file_name="latercera_ultimas.csv", mime="text/csv", use_container_width=True, key="csv_ult")
        except Exception as e:
            st.error(f"Error Excel: {e}")
        with st.expander("🔍 Ver categorías completas raw"):
            st.dataframe(df_show[["Fecha","Categoría","Categorias_raw","Titular"]], use_container_width=True, hide_index=True)

# ---------------------------------------------------------
# SECCIÓN 4: GUÍA PARA COMPARTIR EN NUBE
# ---------------------------------------------------------
elif menu == "📦 Guía para Compartir (Nube)":
    st.title("📦 Guía de Despliegue en la Nube (Streamlit Cloud)")
    st.markdown("""
Sigue estos simples pasos para publicar tu aplicación web de investigación de forma gratuita y poder abrirla en cualquier PC, Tablet o Smartphone con un enlace web permanente.

### Paso 1: GitHub (ya hecho)
Tu repo: **https://github.com/kvil2025/investiga_prensa** — rama `main`, archivo `app_investigacion.py`.

### Paso 2: Streamlit Cloud
1. Entra a [share.streamlit.io](https://share.streamlit.io/) → **New app**
2. Repository: `kvil2025/investiga_prensa` — Branch: `main` — Main file: `app_investigacion.py`
3. **Deploy!** — Cada `git push` redeploya automático en 1-2 min.

Tu app live: **https://investigaprensa-jqtvokkttgmpwq3fdxfcyt.streamlit.app/**

### Novedades de esta versión
- **Buscador La Tercera histórico** (2015-Actualidad) — mismo motor RSS que Emol, con año/día exacto.
- **Últimas Noticias La Tercera** — RSS oficial directo, filtro por categoría + palabra, cache 10 min.
""")
