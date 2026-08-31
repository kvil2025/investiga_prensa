import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime
import io
import openpyxl

st.set_page_config(
    page_title="Investigador Prensa Chile - Emol, La Tercera & LUN",
    page_icon="🇨🇱",
    layout="wide"
)

st.sidebar.title("🧭 Menú de Navegación")
menu = st.sidebar.radio("Ir a:", [
    "🥔 Buscador Emol (El Mercurio)",
    "📰 Buscador La Tercera (2015-Actualidad)",
    "🗞️ Buscador Las Últimas Noticias (LUN)",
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
            return pd.DataFrame(columns=["Fecha","Medio","Titular","Enlace Directo"]), f"HTTP {resp.status_code}"
        soup = BeautifulSoup(resp.content, 'xml')
        items = soup.find_all('item')
        res = []
        for it in items:
            title = it.title.text.strip() if it.title else "Sin título"
            for suf in [" - La Tercera", " - Emol", " - BioBioChile", " - Cooperativa", " - LUN", " - Las Últimas Noticias"]:
                if title.endswith(suf):
                    title = title[:-len(suf)].strip()
            link = it.link.text.strip() if it.link else "#"
            pub = it.pubDate.text.strip() if it.pubDate else "Fecha no disponible"
            try:
                fecha = pd.to_datetime(pub).strftime("%Y-%m-%d %H:%M")
            except Exception:
                fecha = pub
            res.append({"Fecha": fecha, "Medio": site, "Titular": title, "Enlace Directo": link})
        if not res:
            return pd.DataFrame(columns=["Fecha","Medio","Titular","Enlace Directo"]), None
        df = pd.DataFrame(res)
        df["Medio"] = df["Medio"].replace({"emol.com": "El Mercurio (Emol)", "latercera.com": "La Tercera", "lun.com": "Las Últimas Noticias (LUN)"})
        return df, None
    except Exception as e:
        return pd.DataFrame(columns=["Fecha","Medio","Titular","Enlace Directo"]), str(e)

def filtrar_por_contexto(df: pd.DataFrame, kw: str, modo: str):
    """Refina para evitar falsos positivos donde kw solo aparece fuera del cuerpo.
    modo: 'titular' -> kw debe estar en Titular (proxy de cuerpo principal, rápido y fiable).
           'cuerpo'  -> intenta descargar HTML y buscar kw en <p> (lento, no siempre funciona por paywall/JS).
    Si modo es 'ninguno', retorna df sin filtrar.
    """
    if df.empty or not kw.strip() or modo == "ninguno":
        return df, 0
    kw_low = kw.strip().lower()
    if modo == "titular":
        mask = df["Titular"].str.lower().str.contains(kw_low, na=False)
        filtrado = df[mask].copy()
        return filtrado, len(df) - len(filtrado)
    if modo == "cuerpo":
        # intento de validación en cuerpo - best effort, no bloquea si falla
        def en_cuerpo(url, kw_low):
            try:
                # LUN y otros: intentar fetch directo; Google News links son wrappers, se intentará resolver
                # Si es news.google.com, no se puede resolver sin decodificar, se deja pasar como titular
                if "news.google.com" in url:
                    return None  # no verificable
                r = requests.get(url, headers={'User-Agent':'Mozilla/5.0'}, timeout=8)
                if r.status_code != 200:
                    return None
                # LUN viene en iso-8859-1
                try:
                    html = r.content.decode(r.encoding or 'utf-8', errors='ignore')
                except Exception:
                    html = r.text
                soup = BeautifulSoup(html, 'html.parser')
                # extraer párrafos principales
                texto = " ".join([p.get_text(" ", strip=True) for p in soup.find_all("p")])
                if not texto:
                    texto = soup.get_text(" ", strip=True)
                return kw_low in texto.lower()
            except Exception:
                return None
        keep = []
        descartados = 0
        for _, row in df.iterrows():
            res = en_cuerpo(row["Enlace Directo"], kw_low)
            if res is None:
                # no verificable -> mantener si titular contiene kw, sino descartar
                if kw_low in str(row["Titular"]).lower():
                    keep.append(True)
                else:
                    keep.append(False)
                    descartados += 1
            elif res:
                keep.append(True)
            else:
                keep.append(False)
                descartados += 1
        return df[keep].copy(), descartados
    return df, 0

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
# SECCIÓN 3: BUSCADOR LAS ÚLTIMAS NOTICIAS (LUN) — HISTÓRICO
# ---------------------------------------------------------
elif menu == "🗞️ Buscador Las Últimas Noticias (LUN)":
    st.title("🗞️ Investigador Las Últimas Noticias — LUN (2015-Actualidad)")
    st.markdown("Busca con el **mismo motor** que Emol/La Tercera (Google News RSS → `site:lun.com`) + cache 1h + Excel con hipervínculos. Diario **Las Últimas Noticias** (www.lun.com).")
    st.sidebar.header("🔍 Parámetros LUN")
    keyword_lun = st.sidebar.text_input("Palabra clave:", value="violencia", key="kw_lun")
    year_lun = st.sidebar.selectbox("Filtrar por Año exacto:", list(range(2026, 2014, -1)), key="y_lun")
    use_exact_lun = st.sidebar.checkbox("Buscar en un día específico", key="chk_lun")
    exact_date_lun = st.sidebar.date_input("Selecciona fecha exacta", value=datetime(2023, 3, 8), key="date_lun")
    st.sidebar.divider()
    st.sidebar.subheader("🎯 Precisión (evitar falsos positivos)")
    st.sidebar.caption("LUN puede traer noticias donde tu palabra solo aparece en sidebar/relacionados, no en la nota central.")
    modo_lun = st.sidebar.radio("Filtrar por contexto:", ["Sin filtro (Google tal cual)", "Solo si palabra está en titular (recomendado)", "Validar en cuerpo (scraping, lento)"], index=1, key="modo_lun")
    modo_map = {"Sin filtro (Google tal cual)": "ninguno", "Solo si palabra está en titular (recomendado)": "titular", "Validar en cuerpo (scraping, lento)": "cuerpo"}
    modo_val = modo_map[modo_lun]
    btn_lun = st.sidebar.button("🔎 Buscar en LUN", type="primary", use_container_width=True)
    if "df_lun" not in st.session_state:
        st.session_state.df_lun = pd.DataFrame(columns=["Fecha","Medio","Titular","Enlace Directo"])
    if "lun_descartados" not in st.session_state:
        st.session_state.lun_descartados = 0
    if btn_lun:
        if not keyword_lun.strip():
            st.sidebar.warning("Ingresa palabra clave.")
        else:
            with st.spinner("Consultando Las Últimas Noticias (LUN)..."):
                df, err = search_google_news("lun.com", keyword_lun.strip(), year_lun, use_exact_lun, exact_date_lun.strftime("%Y-%m-%d") if use_exact_lun else "")
                if err:
                    st.error(f"Error: {err}")
                    df = pd.DataFrame(columns=["Fecha","Medio","Titular","Enlace Directo"])
                # Refinamiento por contexto
                if not df.empty and modo_val != "ninguno":
                    df_f, descartados = filtrar_por_contexto(df, keyword_lun.strip(), modo_val)
                    st.session_state.lun_descartados = descartados
                    df = df_f
                else:
                    st.session_state.lun_descartados = 0
                st.session_state.df_lun = df
    df_res_lun = st.session_state.df_lun
    c1, c2, c3 = st.columns(3)
    c1.metric("Resultados Verificados", len(df_res_lun))
    c2.metric("Descartados (fuera de contexto)", st.session_state.get("lun_descartados", 0))
    c3.metric("Fuente", "LUN")
    st.caption(f"Query: `site:lun.com {keyword_lun} after:{year_lun}-01-01 before:{year_lun}-12-31` — via news.google.com/rss | Modo: `{modo_lun}` | Nota: Google indexa lun.com pero el link es wrapper news.google.com; validación cuerpo usa titular como fallback.")
    if modo_val == "cuerpo":
        st.warning("⚠️ 'Validar en cuerpo' descarga cada noticia (puede tardar 10-20s) y LUN es JS/papél - si falla, se usa titular como respaldo.")
    st.divider()
    st.subheader("📋 Tabla LUN — Histórico")
    if df_res_lun.empty:
        st.info("💡 Configura palabra/año y presiona **Buscar en LUN**. Si elegiste 'Solo titular' y ves 0, prueba 'Sin filtro' o un término más general ('violencia' > 'femicidio' para LUN).")
        if st.session_state.get("lun_descartados",0) > 0:
            st.caption(f"Se descartaron {st.session_state.lun_descartados} noticias donde '{keyword_lun}' no estaba en titular/cuerpo.")
    else:
        st.dataframe(df_res_lun, column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")}, use_container_width=True, hide_index=True)
        if st.session_state.get("lun_descartados",0) > 0:
            st.caption(f"🔍 Filtrados {st.session_state.lun_descartados} falsos positivos — palabra fuera del titular/cuerpo principal.")
        try:
            xlsx = to_excel(df_res_lun, "Resultados LUN")
            st.download_button("📥 Descargar Excel LUN (hipervínculos)", data=xlsx, file_name=f"lun_historico_{keyword_lun.strip().replace(' ','_')}_{year_lun}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True, type="primary", key="dl_lun_hist")
            st.download_button("⬇️ CSV", data=df_res_lun.to_csv(index=False, encoding="utf-8-sig"), file_name="lun_historico.csv", mime="text/csv", use_container_width=True, key="csv_lun_hist")
        except Exception as e:
            st.error(f"Error Excel: {e}")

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
- **Buscador Las Últimas Noticias (LUN)** — histórico 2015-Actualidad vía `site:lun.com`, mismo motor Google News RSS + cache 1h.
""")
