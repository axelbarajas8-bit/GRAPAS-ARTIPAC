import streamlit as st
import pandas as pd
from datetime import date

st.set_page_config(page_title="Semáforo OC – Control Tower", page_icon="🚦", layout="wide")

UMBRAL_AMARILLO = 3

def semaforo(dias, comentario, estatus):
    """
    El semáforo respeta los Comentarios y Estatus del Excel como fuente de verdad:
    - Cerrado o Recibido → ⚪ gris (ya completada)
    - En tiempo + días > UMBRAL → 🟢
    - En tiempo + días <= UMBRAL → 🟡
    - En tiempo + días < 0 → 🔴
    - Sin dato → ⚪
    """
    comentario = str(comentario).strip() if pd.notna(comentario) else ""
    estatus = str(estatus).strip() if pd.notna(estatus) else ""

    # Si está cerrado o recibido, no aplica semáforo de alerta
    if comentario.lower() == "cerrado" or estatus.lower() == "recibido":
        return "⚫"

    if dias is None or pd.isna(dias):
        return "⚪"
    dias = int(dias)
    if dias < 0:
        return "🔴"
    elif dias <= UMBRAL_AMARILLO:
        return "🟡"
    else:
        return "🟢"

def explicacion(dias, estatus, comentario):
    comentario = str(comentario).strip() if pd.notna(comentario) else ""
    estatus_str = str(estatus).strip() if pd.notna(estatus) else ""

    if comentario.lower() == "cerrado" or estatus_str.lower() == "recibido":
        return f"**✅ OC Cerrada/Recibida** — Esta orden ya fue recibida en almacén. Estatus: {estatus_str}. No requiere seguimiento activo."

    if dias is None or pd.isna(dias):
        return "Sin fecha objetivo registrada — no es posible calcular el semáforo."
    dias = int(dias)
    if dias < 0:
        return f"**La OC lleva {abs(dias)} día(s) de retraso** en la etapa actual ({estatus_str}). La fecha objetivo ya venció. Se requiere acción inmediata."
    elif dias <= UMBRAL_AMARILLO:
        return f"**Quedan solo {dias} día(s)** para que venza el objetivo de la etapa actual ({estatus_str}). Monitorear de cerca y asegurar avance."
    else:
        return f"**{dias} días restantes** dentro del tiempo objetivo. La etapa actual ({estatus_str}) avanza en tiempo. ✓"

def fmt_fecha(f):
    try:
        return pd.to_datetime(f).strftime('%d/%m/%Y')
    except:
        return "—"

def label_semaforo(x):
    return {
        "🔴": "Rojo — Vencidas",
        "🟡": "Amarillo — Por vencer",
        "🟢": "Verde — En tiempo",
        "⚫": "Cerradas / Recibidas",
        "⚪": "Sin fecha"
    }.get(x, x)

# ─────────────────────────────────────────────
st.title("🚦 Control Tower — Semáforo de Embarques")
st.caption(f"Actualizado al {date.today().strftime('%d/%m/%Y')}")

uploaded = st.sidebar.file_uploader("📂 Cargar archivo Excel", type=["xlsx"])

@st.cache_data
def cargar_datos(file):
    # Maestro_Embarques: fila 0 es encabezado real
    raw = pd.read_excel(file, sheet_name="Maestro_Embarques", header=0)
    cols = raw.iloc[0].tolist()
    raw.columns = cols
    df = raw.iloc[1:].reset_index(drop=True)
    # Limpiar columnas basura
    df = df[[c for c in df.columns if str(c).strip() != '*'
             and not str(c).startswith('Unnamed') and pd.notna(c)]]

    # Convertir fechas
    cols_fecha = ['Fecha PO','Fecha Objetivo','Fecha Confirmación',
                  'Entrega EXW','ETD','ETA','Fecha Despacho','Fecha Ingreso Almacén']
    for col in cols_fecha:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors='coerce')

    # Semáforo respetando Comentarios y Estatus del Excel
    df['Semáforo'] = df.apply(
        lambda r: semaforo(
            r.get('Días para Vencimiento Status'),
            r.get('Comentarios'),
            r.get('Estatus')
        ), axis=1
    )

    # Selector único por fila: Semáforo + PO + SKU + Estatus + Responsable
    df['_selector'] = df.apply(
        lambda r: (f"{r['Semáforo']}  {r['PO']}  |  SKU: {r['SKU']}  "
                   f"|  {r['Estatus']}  |  {r.get('Responsable Actual','—')}"),
        axis=1
    )

    # Hoja1: grapas lista para embarque
    df2 = pd.read_excel(file, sheet_name="Hoja1", header=0)
    return df, df2

if uploaded is None:
    st.info("👈 Carga tu archivo Excel desde el panel izquierdo para comenzar.")
    st.markdown("""
**¿Cómo usar esta app?**
1. Haz click en **Browse files** en el panel izquierdo
2. Selecciona tu `Archivo_Maestro_Embarques_Control_Tower_V2.xlsx`
3. Usa los filtros para ver por color, tipo o responsable
4. Selecciona cualquier OC para ver el detalle y la explicación del semáforo

**Lógica del semáforo:**
- 🔴 Vencida — días < 0
- 🟡 Por vencer — 0 a 3 días restantes
- 🟢 En tiempo — más de 3 días restantes
- ⚫ Cerrada/Recibida — ya ingresó al almacén (según Comentarios/Estatus del Excel)
- ⚪ Sin fecha objetivo registrada
    """)
    st.stop()

df_maestro, df_grapas = cargar_datos(uploaded)

# ─── SIDEBAR FILTROS ───
st.sidebar.markdown("---")
st.sidebar.subheader("🔍 Filtros")

todos_colores = ["🔴","🟡","🟢","⚫","⚪"]
filtro_color = st.sidebar.multiselect(
    "Semáforo",
    options=todos_colores,
    default=["🔴","🟡","🟢","⚪"],  # Cerradas ocultas por default
    format_func=label_semaforo
)

filtro_tipo = st.sidebar.multiselect(
    "Tipo",
    options=sorted(df_maestro['Tipo'].dropna().unique()),
    default=sorted(df_maestro['Tipo'].dropna().unique())
)

filtro_resp = st.sidebar.multiselect(
    "Responsable",
    options=sorted(df_maestro['Responsable Actual'].dropna().unique()),
    default=sorted(df_maestro['Responsable Actual'].dropna().unique())
)

filtro_estatus = st.sidebar.multiselect(
    "Estatus",
    options=sorted(df_maestro['Estatus'].dropna().unique()),
    default=[e for e in sorted(df_maestro['Estatus'].dropna().unique()) if e != 'Recibido']
)

df_filtrado = df_maestro[
    df_maestro['Semáforo'].isin(filtro_color) &
    df_maestro['Tipo'].isin(filtro_tipo) &
    df_maestro['Responsable Actual'].isin(filtro_resp) &
    df_maestro['Estatus'].isin(filtro_estatus)
].copy()

# ─── TABS ───
tab1, tab2 = st.tabs(["📦 Maestro Embarques", "📋 Grapas — Lista para embarque"])

with tab1:
    c1,c2,c3,c4,c5,c6 = st.columns(6)
    c1.metric("Total OC", len(df_maestro))
    c2.metric("🔴 Vencidas",   len(df_maestro[df_maestro['Semáforo']=="🔴"]))
    c3.metric("🟡 Por vencer", len(df_maestro[df_maestro['Semáforo']=="🟡"]))
    c4.metric("🟢 En tiempo",  len(df_maestro[df_maestro['Semáforo']=="🟢"]))
    c5.metric("⚫ Cerradas",   len(df_maestro[df_maestro['Semáforo']=="⚫"]))
    c6.metric("Mostrando",     len(df_filtrado))

    st.markdown("---")

    opciones_oc = ["— Selecciona una OC para ver el detalle —"] + list(df_filtrado['_selector'])
    seleccion = st.selectbox("👆 Selecciona una OC:", opciones_oc)

    st.subheader("📋 Órdenes activas")
    cols_tabla = ['Semáforo','PO','Tipo','Proveedor','SKU','Descripción','Estatus',
                  'Días para Vencimiento Status','Responsable Actual',
                  'Fecha Objetivo','Comentarios','Acciones Inmediatas']
    cols_exist = [c for c in cols_tabla if c in df_filtrado.columns]
    tabla = df_filtrado[cols_exist].copy()
    tabla['Fecha Objetivo'] = tabla['Fecha Objetivo'].apply(fmt_fecha)
    tabla['Días para Vencimiento Status'] = tabla['Días para Vencimiento Status'].apply(
        lambda x: f"{int(x)} días" if pd.notna(x) else "—")

    st.dataframe(tabla, use_container_width=True, hide_index=True,
        column_config={
            "Semáforo": st.column_config.TextColumn("🚦", width=55),
            "PO": st.column_config.TextColumn("No. OC", width=90),
            "Tipo": st.column_config.TextColumn("Tipo", width=70),
            "Proveedor": st.column_config.TextColumn("Proveedor", width=200),
            "SKU": st.column_config.TextColumn("SKU", width=75),
            "Descripción": st.column_config.TextColumn("Descripción", width=250),
            "Estatus": st.column_config.TextColumn("Estatus", width=110),
            "Días para Vencimiento Status": st.column_config.TextColumn("Días Rest.", width=90),
            "Responsable Actual": st.column_config.TextColumn("Responsable", width=120),
            "Fecha Objetivo": st.column_config.TextColumn("Fecha Objetivo", width=110),
            "Comentarios": st.column_config.TextColumn("Comentarios", width=100),
            "Acciones Inmediatas": st.column_config.TextColumn("Acciones", width=280),
        })

    # ─── PANEL DETALLE ───
    if seleccion != "— Selecciona una OC para ver el detalle —":
        row = df_maestro[df_maestro['_selector'] == seleccion].iloc[0]
        color   = row['Semáforo']
        dias    = row.get('Días para Vencimiento Status')
        estatus = row.get('Estatus','—')
        comentario = row.get('Comentarios','')

        borde = {'🔴':'#e74c3c','🟡':'#f39c12','🟢':'#27ae60',
                 '⚫':'#555555','⚪':'#aaa'}.get(color,'#aaa')

        st.markdown("---")
        st.subheader(f"🔍 Detalle: {row['PO']} — SKU {row.get('SKU','—')}")
        st.markdown(f"""
        <div style="background:#f8f9fa;border-radius:12px;padding:20px 24px;
                    margin-bottom:16px;border-left:6px solid {borde};">
            <h2 style="margin:0 0 6px 0;">{color} &nbsp; OC {row['PO']} &nbsp;|&nbsp; SKU: {row.get('SKU','—')}</h2>
            <p style="margin:4px 0;color:#555;font-size:15px;">
                <b>Descripción:</b> {row.get('Descripción','—')}
            </p>
            <p style="margin:4px 0;color:#555;font-size:14px;">
                <b>Proveedor:</b> {row.get('Proveedor','—')} &nbsp;|&nbsp;
                <b>Tipo:</b> {row.get('Tipo','—')} &nbsp;|&nbsp;
                <b>Responsable:</b> {row.get('Responsable Actual','—')} &nbsp;|&nbsp;
                <b>Estatus:</b> {estatus} &nbsp;|&nbsp;
                <b>Comentarios:</b> {comentario}
            </p>
        </div>""", unsafe_allow_html=True)

        st.markdown("#### ¿Por qué este color?")
        exp = explicacion(dias, estatus, comentario)
        if color == "🔴":   st.error(exp)
        elif color == "🟡": st.warning(exp)
        elif color == "🟢": st.success(exp)
        elif color == "⚫": st.success(exp)
        else:               st.info(exp)

        st.markdown("#### 📅 Timeline")
        etapas = [
            ("PO Colocada",    row.get('Fecha PO')),
            ("Confirmación",   row.get('Fecha Confirmación')),
            ("Entrega EXW",    row.get('Entrega EXW')),
            ("ETD",            row.get('ETD')),
            ("ETA",            row.get('ETA')),
            ("Despacho",       row.get('Fecha Despacho')),
            ("Ingreso Almacén",row.get('Fecha Ingreso Almacén')),
        ]
        tcols = st.columns(len(etapas))
        for i,(nombre,fecha) in enumerate(etapas):
            with tcols[i]:
                if pd.notna(fecha):
                    st.markdown(
                        f'<div style="text-align:center;padding:8px;background:#e9f7ef;'
                        f'border-radius:8px;"><div style="font-size:11px;color:#666;">{nombre}</div>'
                        f'<div style="font-size:12px;font-weight:600;color:#1e8449;">{fmt_fecha(fecha)}</div>'
                        f'<div style="font-size:16px;">✅</div></div>',
                        unsafe_allow_html=True)
                else:
                    st.markdown(
                        f'<div style="text-align:center;padding:8px;background:#f8f9fa;'
                        f'border-radius:8px;"><div style="font-size:11px;color:#666;">{nombre}</div>'
                        f'<div style="font-size:12px;color:#aaa;">Pendiente</div>'
                        f'<div style="font-size:16px;">○</div></div>',
                        unsafe_allow_html=True)

        st.markdown("#### 📋 Información adicional")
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

    # Filtro rápido por Riesgo
    if 'Riesgo' in df_grapas.columns:
        filtro_riesgo = st.multiselect(
            "Filtrar por Riesgo:",
            options=sorted(df_grapas['Riesgo'].dropna().unique()),
            default=sorted(df_grapas['Riesgo'].dropna().unique())
        )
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
st.caption(
    f"🚦 Semáforo: 🔴 Vencida (días < 0)  |  "
    f"🟡 Por vencer (0–{UMBRAL_AMARILLO} días)  |  "
    f"🟢 En tiempo (>{UMBRAL_AMARILLO} días)  |  "
    f"⚫ Cerrada/Recibida  |  ⚪ Sin fecha objetivo  —  "
    f"Fuente de verdad: columna Comentarios + Estatus del Excel"
)
