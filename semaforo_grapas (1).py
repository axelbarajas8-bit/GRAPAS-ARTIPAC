import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="Semáforo OC – Control Tower", page_icon="🚦", layout="wide")

UMBRAL_AMARILLO = 3
ARCHIVO_DATOS = "Copia_de_Archivo_Maestro_Embarques_Control_Tower_V2.xlsx"

def semaforo(dias, comentario, estatus):
    comentario = str(comentario).strip() if pd.notna(comentario) else ""
    estatus = str(estatus).strip() if pd.notna(estatus) else ""
    if comentario.lower() == "cerrado" or estatus.lower() == "recibido":
        return "⚫"
    if dias is None or pd.isna(dias):
        return "⚪"
    dias = int(dias)
    if dias < 0:   return "🔴"
    elif dias <= UMBRAL_AMARILLO: return "🟡"
    else: return "🟢"

def semaforo_po(filas):
    """Semáforo general de una PO: el peor color entre todas sus partidas."""
    orden = ["🔴","🟡","🟢","⚪","⚫"]
    for c in orden:
        if c in filas['Semáforo'].values:
            return c
    return "⚪"

def explicacion(dias, estatus, comentario):
    comentario = str(comentario).strip() if pd.notna(comentario) else ""
    estatus_str = str(estatus).strip() if pd.notna(estatus) else ""
    if comentario.lower() == "cerrado" or estatus_str.lower() == "recibido":
        return f"**✅ OC Cerrada/Recibida** — Ya ingresó a almacén. Estatus: {estatus_str}."
    if dias is None or pd.isna(dias):
        return "Sin fecha objetivo registrada."
    dias = int(dias)
    if dias < 0:
        return f"**{abs(dias)} día(s) de retraso** en etapa {estatus_str}. Acción inmediata requerida."
    elif dias <= UMBRAL_AMARILLO:
        return f"**Solo {dias} día(s) restantes** en etapa {estatus_str}. Monitorear de cerca."
    else:
        return f"**{dias} días restantes.** Etapa {estatus_str} avanza en tiempo. ✓"

def fmt_fecha(f):
    try: return pd.to_datetime(f).strftime('%d/%m/%Y')
    except: return "—"

def label_semaforo(x):
    return {"🔴":"Rojo — Vencidas","🟡":"Amarillo — Por vencer","🟢":"Verde — En tiempo",
            "⚫":"Cerradas / Recibidas","⚪":"Sin fecha"}.get(x, x)

def borde_color(c):
    return {'🔴':'#e74c3c','🟡':'#f39c12','🟢':'#27ae60','⚫':'#555','⚪':'#aaa'}.get(c,'#aaa')

@st.cache_data
def cargar_datos():
    raw = pd.read_excel(ARCHIVO_DATOS, sheet_name="Maestro_Embarques", header=0)
    cols = raw.iloc[0].tolist()
    raw.columns = cols
    df = raw.iloc[1:].reset_index(drop=True)
    df = df[[c for c in df.columns if str(c).strip() != '*'
             and not str(c).startswith('Unnamed') and pd.notna(c)]]
    cols_fecha = ['Fecha PO','Fecha Objetivo','Fecha Confirmación',
                  'Entrega EXW','ETD','ETA','Fecha Despacho','Fecha Ingreso Almacén']
    for col in cols_fecha:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')
    df['Semáforo'] = df.apply(
        lambda r: semaforo(r.get('Días para Vencimiento Status'),
                           r.get('Comentarios'), r.get('Estatus')), axis=1)
    df2 = pd.read_excel(ARCHIVO_DATOS, sheet_name="Hoja1", header=0)
    return df, df2

# ─────────────────────────────────────────────
st.title("🚦 Control Tower — Semáforo de Embarques")
st.caption(f"Actualizado al {date.today().strftime('%d/%m/%Y')}")

try:
    df_maestro, df_grapas = cargar_datos()
except Exception as e:
    st.error(f"No se pudo cargar el archivo de datos: {e}")
    st.stop()

# ─── SIDEBAR FILTROS ───
st.sidebar.markdown("---")
st.sidebar.subheader("🔍 Filtros")

filtro_color = st.sidebar.multiselect("Semáforo", options=["🔴","🟡","🟢","⚫","⚪"],
    default=["🔴","🟡","🟢","⚪"], format_func=label_semaforo)
filtro_tipo = st.sidebar.multiselect("Tipo",
    options=sorted(df_maestro['Tipo'].dropna().unique()),
    default=sorted(df_maestro['Tipo'].dropna().unique()))
filtro_resp = st.sidebar.multiselect("Responsable",
    options=sorted(df_maestro['Responsable Actual'].dropna().unique()),
    default=sorted(df_maestro['Responsable Actual'].dropna().unique()))
filtro_estatus = st.sidebar.multiselect("Estatus",
    options=sorted(df_maestro['Estatus'].dropna().unique()),
    default=[e for e in sorted(df_maestro['Estatus'].dropna().unique()) if e != 'Recibido'])

df_filtrado = df_maestro[
    df_maestro['Semáforo'].isin(filtro_color) &
    df_maestro['Tipo'].isin(filtro_tipo) &
    df_maestro['Responsable Actual'].isin(filtro_resp) &
    df_maestro['Estatus'].isin(filtro_estatus)
].copy()

# ─── TABS ───
tab1, tab2 = st.tabs(["📦 Maestro Embarques", "📋 Grapas — Lista para embarque"])

with tab1:
    # Métricas
    c1,c2,c3,c4,c5,c6 = st.columns(6)
    c1.metric("Total OC", len(df_maestro))
    c2.metric("🔴 Vencidas",   len(df_maestro[df_maestro['Semáforo']=="🔴"]))
    c3.metric("🟡 Por vencer", len(df_maestro[df_maestro['Semáforo']=="🟡"]))
    c4.metric("🟢 En tiempo",  len(df_maestro[df_maestro['Semáforo']=="🟢"]))
    c5.metric("⚫ Cerradas",   len(df_maestro[df_maestro['Semáforo']=="⚫"]))
    c6.metric("Mostrando",     len(df_filtrado))

    st.markdown("---")

    # ── SELECTOR POR PO (una línea por PO, no por partida) ──
    # Calcular semáforo general por PO
    po_semaforo = df_filtrado.groupby('PO').apply(semaforo_po).reset_index()
    po_semaforo.columns = ['PO', 'Semáforo_PO']
    po_info = df_filtrado.groupby('PO').agg(
        Proveedor=('Proveedor', 'first'),
        Tipo=('Tipo', 'first'),
        Responsable=('Responsable Actual', 'first'),
        Partidas=('SKU', 'count')
    ).reset_index()
    po_resumen = po_info.merge(po_semaforo, on='PO')
    po_resumen['_selector_po'] = po_resumen.apply(
        lambda r: f"{r['Semáforo_PO']}  {r['PO']}  |  {r['Proveedor']}  |  {r['Partidas']} partida(s)  |  {r['Responsable']}",
        axis=1
    )

    opciones_po = ["— Selecciona una PO para ver sus partidas —"] + list(po_resumen['_selector_po'])
    seleccion_po = st.selectbox("👆 Selecciona una PO:", opciones_po)

    st.markdown("---")

    if seleccion_po == "— Selecciona una PO para ver sus partidas —":
        # Tabla resumen por PO
        st.subheader("📋 Resumen por PO")
        tabla_po = po_resumen[['Semáforo_PO','PO','Proveedor','Tipo','Responsable','Partidas']].copy()
        tabla_po.columns = ['🚦','No. PO','Proveedor','Tipo','Responsable','# Partidas']
        st.dataframe(tabla_po, use_container_width=True, hide_index=True,
            column_config={
                "🚦": st.column_config.TextColumn("🚦", width=55),
                "No. PO": st.column_config.TextColumn("No. PO", width=90),
                "Proveedor": st.column_config.TextColumn("Proveedor", width=220),
                "Tipo": st.column_config.TextColumn("Tipo", width=80),
                "Responsable": st.column_config.TextColumn("Responsable", width=130),
                "# Partidas": st.column_config.NumberColumn("# Partidas", width=90),
            })
    else:
        # Extraer PO seleccionada
        po_sel = seleccion_po.split("  |  ")[0].replace("🔴","").replace("🟡","").replace("🟢","").replace("⚫","").replace("⚪","").strip()
        partidas = df_filtrado[df_filtrado['PO'].astype(str) == po_sel].copy()
        row_po = po_resumen[po_resumen['PO'].astype(str) == po_sel].iloc[0]
        color_po = row_po['Semáforo_PO']

        # Encabezado de la PO
        st.markdown(f"""
        <div style="background:#f8f9fa;border-radius:12px;padding:18px 24px;
                    margin-bottom:16px;border-left:6px solid {borde_color(color_po)};">
            <h2 style="margin:0 0 6px 0;">{color_po} &nbsp; PO {po_sel}</h2>
            <p style="margin:4px 0;color:#555;font-size:14px;">
                <b>Proveedor:</b> {row_po['Proveedor']} &nbsp;|&nbsp;
                <b>Tipo:</b> {row_po['Tipo']} &nbsp;|&nbsp;
                <b>Responsable:</b> {row_po['Responsable']} &nbsp;|&nbsp;
                <b>Total partidas:</b> {row_po['Partidas']}
            </p>
        </div>""", unsafe_allow_html=True)

        # Tabla de partidas de esa PO
        st.subheader(f"📦 Partidas de {po_sel}")
        cols_part = ['Semáforo','SKU','Descripción','Estatus','Días para Vencimiento Status',
                     'Fecha Objetivo','Comentarios','Acciones Inmediatas']
        cols_exist = [c for c in cols_part if c in partidas.columns]
        tabla_part = partidas[cols_exist].copy()
        tabla_part['Fecha Objetivo'] = tabla_part['Fecha Objetivo'].apply(fmt_fecha)
        tabla_part['Días para Vencimiento Status'] = tabla_part['Días para Vencimiento Status'].apply(
            lambda x: f"{int(x)} días" if pd.notna(x) else "—")

        st.dataframe(tabla_part, use_container_width=True, hide_index=True,
            column_config={
                "Semáforo": st.column_config.TextColumn("🚦", width=55),
                "SKU": st.column_config.TextColumn("SKU", width=80),
                "Descripción": st.column_config.TextColumn("Descripción", width=260),
                "Estatus": st.column_config.TextColumn("Estatus", width=120),
                "Días para Vencimiento Status": st.column_config.TextColumn("Días Rest.", width=90),
                "Fecha Objetivo": st.column_config.TextColumn("Fecha Objetivo", width=110),
                "Comentarios": st.column_config.TextColumn("Comentarios", width=100),
                "Acciones Inmediatas": st.column_config.TextColumn("Acciones", width=280),
            })

        # Detalle por partida
        st.subheader("🔍 Detalle por partida")
        opciones_sku = ["— Selecciona una partida para ver el detalle completo —"] + \
            [f"{r['Semáforo']}  SKU: {r['SKU']}  |  {r['Descripción']}  |  {r['Estatus']}"
             for _, r in partidas.iterrows()]
        seleccion_sku = st.selectbox("👆 Selecciona una partida:", opciones_sku)

        if seleccion_sku != "— Selecciona una partida para ver el detalle completo —":
            sku_sel = seleccion_sku.split("SKU: ")[1].split("  |  ")[0].strip()
            row = partidas[partidas['SKU'].astype(str) == sku_sel].iloc[0]
            color = row['Semáforo']
            dias = row.get('Días para Vencimiento Status')
            estatus = row.get('Estatus','—')
            comentario = row.get('Comentarios','')

            st.markdown(f"""
            <div style="background:#f8f9fa;border-radius:12px;padding:16px 20px;
                        margin:12px 0;border-left:6px solid {borde_color(color)};">
                <h3 style="margin:0 0 4px 0;">{color} SKU: {sku_sel}</h3>
                <p style="margin:0;color:#555;font-size:14px;">
                    <b>Descripción:</b> {row.get('Descripción','—')} &nbsp;|&nbsp;
                    <b>Estatus:</b> {estatus} &nbsp;|&nbsp;
                    <b>Comentarios:</b> {comentario}
                </p>
            </div>""", unsafe_allow_html=True)

            exp = explicacion(dias, estatus, comentario)
            if color == "🔴":   st.error(exp)
            elif color == "🟡": st.warning(exp)
            elif color == "🟢": st.success(exp)
            elif color == "⚫": st.success(exp)
            else:               st.info(exp)

            # Timeline
            st.markdown("#### 📅 Timeline")
            etapas = [("PO Colocada",row.get('Fecha PO')),("Confirmación",row.get('Fecha Confirmación')),
                      ("Entrega EXW",row.get('Entrega EXW')),("ETD",row.get('ETD')),
                      ("ETA",row.get('ETA')),("Despacho",row.get('Fecha Despacho')),
                      ("Ingreso Almacén",row.get('Fecha Ingreso Almacén'))]
            tcols = st.columns(len(etapas))
            for i,(nombre,fecha) in enumerate(etapas):
                with tcols[i]:
                    if pd.notna(fecha):
                        st.markdown(f'<div style="text-align:center;padding:8px;background:#e9f7ef;border-radius:8px;"><div style="font-size:11px;color:#666;">{nombre}</div><div style="font-size:12px;font-weight:600;color:#1e8449;">{fmt_fecha(fecha)}</div><div style="font-size:16px;">✅</div></div>', unsafe_allow_html=True)
                    else:
                        st.markdown(f'<div style="text-align:center;padding:8px;background:#f8f9fa;border-radius:8px;"><div style="font-size:11px;color:#666;">{nombre}</div><div style="font-size:12px;color:#aaa;">Pendiente</div><div style="font-size:16px;">○</div></div>', unsafe_allow_html=True)

            # Info adicional
            st.markdown("#### 📋 Info adicional")
            ca,cb,cc = st.columns(3)
            with ca:
                st.markdown(f"**Cantidad (cajas):** {row.get('Cantidad (cajas)','—')}")
                st.markdown(f"**Mill/Box:** {row.get('Mill/Box','—')}")
                st.markdown(f"**Pallet:** {row.get('Pallet','—')}")
            with cb:
                st.markdown(f"**Num Confirmación:** {row.get('Num confirmación','—')}")
                st.markdown(f"**Días Producción Portal:** {row.get('Días Producción Portal','—')}")
                st.markdown(f"**Días Venc. Compromiso:** {row.get('Días para Vencimiento compromiso','—')}")
            with cc:
                st.markdown(f"**Fecha Objetivo:** {fmt_fecha(row.get('Fecha Objetivo'))}")
                acciones = row.get('Acciones Inmediatas','')
                if pd.notna(acciones) and str(acciones).strip():
                    st.markdown(f"**⚡ Acciones:** {acciones}")

with tab2:
    st.subheader("📋 Grapas — Lista para embarque")
    st.info(f"**{len(df_grapas)} OC** pendientes de iniciar tránsito.")
    if 'Riesgo' in df_grapas.columns:
        filtro_riesgo = st.multiselect("Filtrar por Riesgo:",
            options=sorted(df_grapas['Riesgo'].dropna().unique()),
            default=sorted(df_grapas['Riesgo'].dropna().unique()))
        df_g_filtrado = df_grapas[df_grapas['Riesgo'].isin(filtro_riesgo)]
    else:
        df_g_filtrado = df_grapas
    cols_g = ['PO','Tipo','Proveedor','SKU','Descripción','Cantidad',
              'Fecha Requerida','Fecha PO','Fecha Confirmación',
              'Etapa Actual','Días para Vencimiento','Riesgo','Estatus','Comentarios']
    cols_g_exist = [c for c in cols_g if c in df_g_filtrado.columns]
    tabla_g = df_g_filtrado[cols_g_exist].copy()
    for col in ['Fecha Requerida','Fecha PO','Fecha Confirmación']:
        if col in tabla_g.columns:
            tabla_g[col] = pd.to_datetime(tabla_g[col], errors='coerce').apply(fmt_fecha)
    st.dataframe(tabla_g, use_container_width=True, hide_index=True)

st.markdown("---")
st.caption(f"🚦 🔴 Vencida  |  🟡 Por vencer (0–{UMBRAL_AMARILLO} días)  |  🟢 En tiempo  |  ⚫ Cerrada  |  ⚪ Sin fecha  —  {ARCHIVO_DATOS}")
