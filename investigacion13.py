import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
import numpy as np

# --- CONFIGURACIÓN DE LA PÁGINA ---
st.set_page_config(layout="wide", page_title="Software de Movilidad Forense")

# --- CSS EQUILIBRADO ---
st.markdown("""
    <style>
        .block-container { padding-top: 2.5rem; padding-bottom: 0rem; }
        h1 { font-size: 22px !important; margin-top: -20px; }
        .stSlider { padding-top: 0px; }
        .metric-container { 
            background-color: #f0f2f6; 
            padding: 8px; 
            border-radius: 8px; 
            border: 1px solid #d1d5db;
            margin-bottom: 5px;
        }
        header { visibility: visible !important; height: 3rem; }
    </style>
    """, unsafe_allow_html=True)

# --- 1. DEFINICIÓN DE FUNCIONES (DEBE IR AQUÍ ARRIBA) ---
def draw_sector(m, lat, lon, azimuth, beamwidth, radius_km, color="lime"):
    """Dibuja el área de cobertura de la antena (el 'quesito')"""
    radius = radius_km / 111.32 
    start_angle = azimuth - (beamwidth / 2)
    end_angle = azimuth + (beamwidth / 2)
    points = [[lat, lon]]
    for angle in np.linspace(start_angle, end_angle, 20):
        rad = np.radians(90 - angle)
        points.append([lat + radius * np.sin(rad), lon + radius * np.cos(rad)])
    points.append([lat, lon])
    folium.Polygon(points, color=color, fill=True, fill_opacity=0.4, weight=2).add_to(m)

# --- 2. BARRA LATERAL ---
with st.sidebar:
    st.header("📂 Carga de Datos")
    file_antenas = st.file_uploader("Antenas (Excel)", type=['xlsx'])
    file_movimientos = st.file_uploader("Movimientos (Excel)", type=['xlsx'])
    
    st.divider()
    tipo_mapa = st.radio("Visualización:", ["Satelital", "Común"])
    
    if st.button("Resetear Cámara"):
        if 'map_init_done' in st.session_state:
            del st.session_state['map_init_done']
            st.rerun()

# --- 3. LÓGICA PRINCIPAL ---
if file_antenas and file_movimientos:
    try:
        df_ant = pd.read_excel(file_antenas)
        df_mov = pd.read_excel(file_movimientos)
        df_ant.columns = df_ant.columns.str.strip()
        df_mov.columns = df_mov.columns.str.strip()

        col_abonado = 'Abonado' if 'Abonado' in df_mov.columns else df_mov.columns[0]
        nro_abonado = df_mov[col_abonado].iloc[0]

        for col in ['Lat', 'Long']:
            df_ant[col] = df_ant[col].astype(str).str.replace(',', '.')
            df_ant[col] = pd.to_numeric(df_ant[col], errors='coerce')
            df_ant[col] = df_ant[col].apply(lambda x: -abs(x) if x != 0 else x)

        df_final = pd.merge(df_mov, df_ant, left_on='Celda', right_on='CeldaID')
        df_final['Timestamp'] = pd.to_datetime(df_final['Fecha'].astype(str) + ' ' + df_final['Hora'].astype(str), dayfirst=True, errors='coerce')
        df_final = df_final.dropna(subset=['Timestamp', 'Lat', 'Long']).sort_values('Timestamp').reset_index(drop=True)

        if not df_final.empty:
            st.write(f"**Investigación Abonado:** {nro_abonado}")
            paso = st.slider("Línea de tiempo:", 0, len(df_final) - 1, 0)
            reg = df_final.iloc[paso]

            st.markdown(f"""<div class="metric-container"><h3 style='text-align: center; color: #1e3a8a; margin: 0;'>📅 {reg['Timestamp'].strftime('%d/%m/%Y %H:%M:%S')}</h3></div>""", unsafe_allow_html=True)

            # Lógica de posición de cámara
            if 'map_center' not in st.session_state or 'map_init_done' not in st.session_state:
                st.session_state.map_center = [reg['Lat'], reg['Long']]
                st.session_state.map_zoom = 15
                st.session_state.map_init_done = True 

            tiles = 'https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}' if tipo_mapa == "Satelital" else 'OpenStreetMap'
            
            m = folium.Map(location=st.session_state.map_center, zoom_start=st.session_state.map_zoom, tiles=tiles, attr='Map')

            # Rastro Rojo
            if paso > 0:
                historia = df_final.iloc[:paso+1][['Lat', 'Long']].values.tolist()
                folium.PolyLine(historia, color="red", weight=5).add_to(m)

            # AQUÍ SE USA LA FUNCIÓN DEFINIDA ARRIBA
            draw_sector(m, reg['Lat'], reg['Long'], reg['Azimuth'], reg['A. Horiz'], reg['Rad Cob (KM)'])
            
            folium.Marker([reg['Lat'], reg['Long']], icon=folium.Icon(color='black', icon='signal', prefix='fa')).add_to(m)

            output = st_folium(m, width="100%", height=450, key="mapa_v4", returned_objects=["center", "zoom"])

            if output and output.get("center"):
                st.session_state.map_center = [output["center"]["lat"], output["center"]["lng"]]
            if output and output.get("zoom"):
                st.session_state.map_zoom = output["zoom"]

            c1, c2, c3, c4 = st.columns(4)
            c1.caption(f"**Celda:** {reg['Celda']}")
            c2.caption(f"**Coordenadas:** {reg['Lat']}, {reg['Long']}")
            c3.caption(f"**Azimuth:** {reg['Azimuth']}°")
            c4.caption(f"**Radio:** {reg['Rad Cob (KM)']} KM")

    except Exception as e:
        st.error(f"Error: {e}")

st.markdown("<p style='text-align: center; color: gray; font-size: 10px; margin-top: 10px;'>By Oficial Maidana Jacob</p>", unsafe_allow_html=True)