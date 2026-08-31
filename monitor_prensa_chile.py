import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime
import io
import openpyxl

# --- Config pagina ---
st.set_page_config(
    page_title="Monitor Prensa Chile (2015-Actualidad)",
    page_icon="🇨🇱",
    layout="wide",
    initial_sidebar_state="expanded"
)

MEDIOS = {
    "El Mercurio (Emol)": "emol.com",
    "La Tercera": "latercera.com",
    "BioBioChile": "biobiochile.cl",
    "Cooperativa": "cooperativa.cl",
    "T13 / Tele13": "t13.cl",
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# --- Busqueda real via Google News RSS (robusto, no bloquea) ---
@st.cache_data(ttl=3600, show_spinner=False)
def search_medio(site: str, keyword: str, year: int, use_exact_date: bool, exact_date_str: str):
    """Busca en un sitio especifico via Google News RSS. Cache 1h."""
    if use_exact_date and exact_date_str:
        dt = datetime.strptime(exact_date_str, "%Y-%m-%d")
        d_str = dt.strftime("%Y-%m-%d")
        n_str = (dt + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        query = f"site:{site} {keyword} after:{d_str} before:{n_str}"
    else:
        query = f"site:{site} {keyword} after:{year}-01-01 before:{year}-12-31"

    rss = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=es-419&gl=CL&ceid=CL:es-419"
    try:
        resp = requests.get(rss, headers=HEADERS, timeout=12)
        if resp.status_code != 200:
            return pd.DataFrame(), f"HTTP {resp.status_code}"
        soup = BeautifulSoup(resp.content, "xml")
        items = soup.find_all("item")
        rows = []
        for it in items:
            title = it.title.text.strip() if it.title else "Sin titulo"
            # limpiar sufijo del medio
            for suffix in [" - La Tercera", " - Emol", " - BioBioChile", " - Cooperativa", " - T13"]:
                if title.endswith(suffix):
                    title = title[: -len(suffix)].strip()
            link = it.link.text.strip() if it.link else "#"
            pub = it.pubDate.text.strip() if it.pubDate else "Fecha no disponible"
            # intentar parsear fecha corta
            try:
                dt_parsed = pd.to_datetime(pub)
                fecha_corta = dt_parsed.strftime("%Y-%m-%d")
            except Exception:
                fecha_corta = pub
            rows.append({"Fecha": fecha_corta, "Fecha_raw": pub, "Titular": title, "Enlace Directo": link})
        df = pd.DataFrame(rows)
        return df, None
    except Exception as e:
        return pd.DataFrame(), str(e)


def to_excel_with_hyperlinks(df: pd.DataFrame, sheet_name: str = "Resultados"):
    """Convierte DataFrame a Excel con hipervinculos en columna Enlace Directo."""
    output = io.BytesIO()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    # Anchos
    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 22
    ws.column_dimensions["C"].width = 80
    ws.column_dimensions["D"].width = 18

    headers = list(df.columns)
    # Normalizar headers esperados
    ws.append(headers)
    for cell in ws[1]:
        cell.font = openpyxl.styles.Font(bold=True, color="FFFFFF")
        cell.fill = openpyxl.styles.PatternFill(start_color="2F5496", end_color="2F5496", fill_type="solid")
        cell.alignment = openpyxl.styles.Alignment(horizontal="center", vertical="center")

    for _, row in df.iterrows():
        vals = []
        url = ""
        for h in headers:
            v = str(row[h]) if pd.notna(row[h]) else ""
            if h == "Enlace Directo":
                url = v
                vals.append("Abrir Enlace")
            else:
                vals.append(v)
        ws.append(vals)
        if url and url != "#":
            cell = ws.cell(row=ws.max_row, column=headers.index("Enlace Directo") + 1)
            cell.hyperlink = url
            cell.font = openpyxl.styles.Font(color="0000FF", underline="single")

    # Filtro y freeze
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"
    wb.save(output)
    return output.getvalue()

# --- Sidebar ---
st.sidebar.title("🧭 Monitor Prensa Chile")
st.sidebar.caption("2015 — Actualidad | 5 medios | Cache 1h")

with st.sidebar:
    st.header("🔍 Parametros")
    keyword = st.text_input("Palabra clave", value="femicidio", help="Ej: femicidio, violencia de genero, aborto")
    year = st.selectbox("Ano", list(range(2026, 2014, -1)), index=0)
    use_exact = st.checkbox("Filtrar por dia exacto")
    exact_date = st.date_input("Fecha exacta", value=datetime(2023, 3, 8), disabled=not use_exact)

    st.divider()
    st.subheader("Medios (5)")
    seleccion = {}
    for nombre in MEDIOS:
        seleccion[nombre] = st.checkbox(nombre, value=True)

    buscar = st.button("🔎 Buscar en medios seleccionados", type="primary", use_container_width=True)
    limpiar = st.button("🗑️ Limpiar resultados", use_container_width=True)
    if limpiar:
        for k in list(st.session_state.keys()):
            if k.startswith("df_"):
                del st.session_state[k]
        st.rerun()

    st.divider()
    st.caption("Tip: usa palabras con y sin tilde. Ej: 'violencia de genero' y 'violencia de género'.")

# --- Estado ---
if "resultados" not in st.session_state:
    st.session_state.resultados = {}  # medio -> df

# --- Accion buscar ---
if buscar:
    if not any(seleccion.values()):
        st.sidebar.warning("Selecciona al menos un medio.")
    elif not keyword.strip():
        st.sidebar.warning("Ingresa una palabra clave.")
    else:
        exact_str = exact_date.strftime("%Y-%m-%d") if use_exact else ""
        progress = st.progress(0, text="Iniciando busquedas...")
        medios_activos = [m for m, v in seleccion.items() if v]
        for i, medio in enumerate(medios_activos):
            site = MEDIOS[medio]
            with st.spinner(f"Consultando {medio}..."):
                df, err = search_medio(site, keyword.strip(), year, use_exact, exact_str)
                if err:
                    df = pd.DataFrame()
                # agregar columna medio
                if not df.empty:
                    df.insert(1, "Medio", medio)
                    df = df[["Fecha", "Medio", "Titular", "Enlace Directo"]]
                st.session_state.resultados[medio] = df
            progress.progress((i + 1) / len(medios_activos), text=f"{medio} listo ({len(df)} resultados)")
        progress.empty()
        st.toast(f"Busqueda completada: {sum(len(v) for v in st.session_state.resultados.values())} resultados", icon="✅")

# --- Header principal ---
st.title("🇨🇱 Monitor Prensa Chile")
st.markdown("**Busqueda tabulada con hipervinculos** en 5 medios chilenos (2015–Actualidad). Fuente: Google News RSS + BeautifulSoup (cache 1h, manejo robusto de errores).")

# Metricas
cols = st.columns(5)
for idx, medio in enumerate(MEDIOS):
    dfm = st.session_state.resultados.get(medio, pd.DataFrame())
    cols[idx].metric(medio, len(dfm) if isinstance(dfm, pd.DataFrame) else 0)

# Tabs
tab_labels = ["📊 Todos (consolidado)"] + [f"📰 {m}" for m in MEDIOS]
tabs = st.tabs(tab_labels)

# --- Tab consolidado ---
with tabs[0]:
    # consolidar
    dfs = [df for df in st.session_state.resultados.values() if isinstance(df, pd.DataFrame) and not df.empty]
    if not dfs:
        st.info("💡 Configura tu busqueda en la barra lateral y presiona **Buscar**. Luego veras aqui la tabla consolidada.")
        st.markdown("""
        **Como funciona:**
        - Cada busqueda genera una query `site:medio.cl + palabra + rango de fecha` y consulta `news.google.com/rss`.
        - El HTML/XML se parsea con **BeautifulSoup** (`xml`).
        - Los resultados se **cachean 1 hora** (`@st.cache_data(ttl=3600)`) para evitar sobrecarga.
        - Si Google no responde, se muestra error controlado sin caer la app.
        """)
    else:
        df_all = pd.concat(dfs, ignore_index=True)
        # ordenar por fecha desc si es parseable
        try:
            df_all["_sort"] = pd.to_datetime(df_all["Fecha"], errors="coerce")
            df_all = df_all.sort_values("_sort", ascending=False).drop(columns=["_sort"])
        except Exception:
            pass
        st.subheader(f"📋 Resultados consolidados: {len(df_all)} noticias")
        st.dataframe(
            df_all,
            column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")},
            use_container_width=True,
            hide_index=True,
        )
        # Exportar
        try:
            xlsx = to_excel_with_hyperlinks(df_all, sheet_name="Consolidado")
            st.download_button(
                "📥 Descargar Excel CONSOLIDADO (hipervinculos activos)",
                data=xlsx,
                file_name=f"monitor_prensa_chile_consolidado_{keyword.strip().replace(' ','_')}_{year}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                type="primary",
            )
        except Exception as e:
            st.error(f"Error al generar Excel: {e}")

        # CSV fallback
        st.download_button(
            "⬇️ Descargar CSV (respaldo)",
            data=df_all.to_csv(index=False, encoding="utf-8-sig"),
            file_name=f"monitor_prensa_chile_consolidado_{year}.csv",
            mime="text/csv",
            use_container_width=True,
        )

# --- Tabs por medio ---
for tab_idx, medio in enumerate(MEDIOS, start=1):
    with tabs[tab_idx]:
        dfm = st.session_state.resultados.get(medio, pd.DataFrame())
        st.subheader(f"{medio} — {len(dfm) if isinstance(dfm, pd.DataFrame) else 0} resultados")
        st.caption(f"Site: `{MEDIOS[medio]}` | Query: `site:{MEDIOS[medio]} {keyword} after:{year}-01-01 before:{year}-12-31`")
        if dfm is None or dfm.empty:
            st.info(f"Sin resultados para **{medio}**. Prueba otra palabra clave o cambia el ano.")
        else:
            st.dataframe(
                dfm,
                column_config={"Enlace Directo": st.column_config.LinkColumn("Abrir Noticia", display_text="Abrir Enlace")},
                use_container_width=True,
                hide_index=True,
            )
            try:
                xlsx_m = to_excel_with_hyperlinks(dfm, sheet_name=medio[:20])
                st.download_button(
                    f"📥 Descargar Excel — {medio}",
                    data=xlsx_m,
                    file_name=f"{medio.replace(' ','_').replace('(','').replace(')','')}_{year}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key=f"dl_{medio}",
                )
            except Exception as e:
                st.error(f"Error Excel {medio}: {e}")

st.divider()
with st.expander("📦 Guia rapida: publicar en la nube (Streamlit Cloud)"):
    st.markdown("""
    1. `pip install -r requirements.txt` y prueba `streamlit run monitor_prensa_chile.py`
    2. `git init && git add . && git commit -m \"v1.0\"`
    3. Crea repo en GitHub y `git push -u origin main`
    4. Ve a **share.streamlit.io → New app → selecciona tu repo → Deploy**
    5. Cada `git push` redespliega automatico en 1-2 min.
    Ver `QUICKSTART.md` y `DEPLOY_STREAMLIT_CLOUD.md` para paso a paso.
    """)
