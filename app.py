import streamlit as st
import pandas as pd
import plotly.express as px
import os
from data_processor import process_csv, get_top_keywords
from rag_engine import load_or_create_vector_db, get_llm, ask_rag

# Configuracion de la pagina
st.set_page_config(page_title="Jira Analytics AI", layout="wide", page_icon="📊")

# CSS personalizado para una estetica mas "Dashboard"
st.markdown("""
<style>
    .main { background-color: #f8f9fa; }
    h1, h2, h3 { color: #172b4d; }
    .stButton>button {
        background-color: #0052cc; color: white; border-radius: 6px; border: none; font-weight: bold;
    }
    .stButton>button:hover { background-color: #0065ff; color: white; }
    .metric-card {
        background-color: white; padding: 20px; border-radius: 8px;
        box-shadow: 0 4px 6px rgba(0,0,0,0.05); text-align: center;
    }
</style>
""", unsafe_allow_html=True)

st.title("📊 Sistema de Análisis de Tickets Jira")
st.markdown("Analizador inteligente de historial de soporte con Inteligencia Artificial (Anti-Alucinaciones)")

# Estado de la sesión
if "df" not in st.session_state:
    st.session_state.df = None
if "vectordb" not in st.session_state:
    st.session_state.vectordb = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Barra lateral
with st.sidebar:
    st.header("1. Cargar Datos")
    uploaded_file = st.file_uploader("Sube tu archivo CSV de Jira", type="csv")
    if uploaded_file is not None and st.session_state.df is None:
        with st.spinner("Procesando y limpiando datos..."):
            with open("temp.csv", "wb") as f:
                f.write(uploaded_file.getbuffer())
            st.session_state.df = process_csv("temp.csv")
            st.success(f"¡{len(st.session_state.df)} tickets cargados exitosamente!")
    
    st.header("2. Configurar IA")
    llm_provider = st.selectbox("Proveedor LLM", ["Ollama (Local)", "Groq (Cloud - Llama/Gemma)", "Gemini (Cloud)"])
    api_key = ""
    model_name = "gemma"
    
    if llm_provider == "Gemini (Cloud)":
        api_key = st.text_input("Gemini API Key", type="password", help="Tu llave de Google AI Studio")
        st.caption("Si tu llave dice 'gen-lang-client-...', esa no es la API key de Gemini. Las llaves empiezan con 'AIza...'.")
    elif llm_provider == "Groq (Cloud - Llama/Gemma)":
        api_key = st.text_input("Groq API Key", type="password", help="Consigue una llave gratuita en console.groq.com")
        model_name = st.selectbox("Modelo de Groq", ["llama-3.1-8b-instant", "llama-3.3-70b-versatile", "gemma2-9b-it"])
    else:
        model_name = st.text_input("Modelo de Ollama", value="gemma:2b", help="Ej. gemma:2b, llama3, mistral")
        
    if st.button("Inicializar Motor IA (Indexar DB)"):
        if st.session_state.df is not None:
            with st.spinner("Indexando tickets en Base de Datos Vectorial (Esto puede demorar la primera vez)..."):
                st.session_state.vectordb = load_or_create_vector_db(st.session_state.df)
                st.success("¡Base de datos lista para búsquedas semánticas!")
        else:
            st.error("Por favor, sube un CSV primero.")

# Función para formatear horas a días y horas
def format_time(hours):
    if pd.isna(hours) or hours is None:
        return "N/A"
    dias = int(hours // 24)
    horas_restantes = hours % 24
    if dias > 0:
        return f"{dias}d {horas_restantes:.1f}h"
    else:
        return f"{horas_restantes:.1f}h"

# Contenido principal
if st.session_state.df is not None:
    df_raw = st.session_state.df
    
    st.markdown("### Filtros Globales")
    if 'Periodo' in df_raw.columns:
        periodos = ["Todos los meses"] + sorted([p for p in df_raw['Periodo'].unique() if p != "Desconocido"])
        selected_period = st.selectbox("Seleccionar Mes:", periodos)
        if selected_period != "Todos los meses":
            df = df_raw[df_raw['Periodo'] == selected_period]
        else:
            df = df_raw
    else:
        df = df_raw
    
    tab1, tab2, tab3 = st.tabs(["📈 Dashboard Métricas", "🔍 Explorador de Temas", "💬 Asistente IA (Chatbot)"])
    
    with tab1:
        st.header("Visión General del Rendimiento")
        
        # Metricas principales
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total de Tickets", len(df))
        completados = len(df[df['Estado'].str.lower().isin(['resuelta', 'finalizada'])]) if 'Estado' in df.columns else len(df)
        col2.metric("Tickets Resueltos y Finalizados", completados)
        
        t_res_prom = df['Tiempo Resolucion (Hrs)'].mean() if 'Tiempo Resolucion (Hrs)' in df.columns else 0
        col3.metric("Tiempo Promedio Resolución", format_time(t_res_prom))
        
        t_resp_prom = df['Tiempo Respuesta (Hrs)'].mean() if 'Tiempo Respuesta (Hrs)' in df.columns else 0
        col4.metric("Tiempo Promedio Respuesta", format_time(t_resp_prom))
        
        st.divider()
        
        # Graficos Fila 1: Entradas vs Resueltos Y Tiempo Promedio (Línea)
        col_chart1, col_chart2 = st.columns(2)
        with col_chart1:
            st.subheader("Volumen Mensual (Entradas vs Resueltos)")
            if 'Periodo' in df_raw.columns and 'Fecha Resuelta' in df_raw.columns:
                creados = df_raw[df_raw['Periodo'] != 'Desconocido'].groupby('Periodo').size().reset_index(name='Creados')
                df_raw['Periodo_Res'] = df_raw['Fecha Resuelta'].dt.strftime('%y-%m')
                resueltos = df_raw[df_raw['Periodo_Res'].notna()].groupby('Periodo_Res').size().reset_index(name='Resueltos')
                resueltos = resueltos.rename(columns={'Periodo_Res': 'Periodo'})
                
                vol_mensual = pd.merge(creados, resueltos, on='Periodo', how='outer').fillna(0).sort_values('Periodo')
                vol_melt = vol_mensual.melt(id_vars='Periodo', value_vars=['Creados', 'Resueltos'], var_name='Tipo', value_name='Cantidad')
                
                fig_vol = px.bar(vol_melt, x='Periodo', y='Cantidad', color='Tipo', barmode='group', color_discrete_sequence=['#0052cc', '#36b37e'])
                fig_vol.update_layout(plot_bgcolor='rgba(0,0,0,0)', legend_title_text='Estado')
                fig_vol.update_xaxes(type='category') # Fija el problema de omitir meses
                st.plotly_chart(fig_vol, use_container_width=True)
            else:
                st.info("No se pudieron parsear las fechas para entradas y salidas.")
        
        with col_chart2:
            st.subheader("Línea de Tiempo Promedio (Mes a Mes)")
            if 'Periodo' in df_raw.columns and 'Tiempo Resolucion (Hrs)' in df_raw.columns:
                trend_data = df_raw.groupby('Periodo')['Tiempo Resolucion (Hrs)'].mean().reset_index()
                trend_data = trend_data[trend_data['Periodo'] != 'Desconocido'].sort_values('Periodo')
                if not trend_data.empty:
                    trend_data['Tiempo Resolucion (Días)'] = (trend_data['Tiempo Resolucion (Hrs)'] / 24.0).round(1)
                    fig_line = px.line(trend_data, x='Periodo', y='Tiempo Resolucion (Días)', markers=True, color_discrete_sequence=['#ff5630'])
                    fig_line.update_layout(plot_bgcolor='rgba(0,0,0,0)', yaxis_title="Días Promedio")
                    fig_line.update_xaxes(type='category')
                    st.plotly_chart(fig_line, use_container_width=True)
                else:
                    st.info("No hay datos de tiempo suficientes.")

        st.divider()
        
        # Graficos Fila 2: Análisis de Demanda Diaria (Mes y Semana)
        col_chart_days, col_chart_heat = st.columns(2)
        with col_chart_days:
            st.subheader("Picos de Demanda (Días del Mes)")
            if 'Dia Mes' in df.columns:
                day_counts = df['Dia Mes'].value_counts().reset_index()
                day_counts.columns = ['Día del Mes', 'Cantidad de Tickets']
                day_counts = day_counts.dropna().sort_values('Día del Mes')
                
                if not day_counts.empty:
                    fig_days = px.bar(day_counts, x='Día del Mes', y='Cantidad de Tickets', color_discrete_sequence=['#6554c0'])
                    fig_days.update_xaxes(tickmode='linear', dtick=2)
                    fig_days.update_layout(plot_bgcolor='rgba(0,0,0,0)')
                    st.plotly_chart(fig_days, use_container_width=True)
                else:
                    st.info("No hay datos de fecha para contar los días.")
                    
        with col_chart_heat:
            st.subheader("Heatmap (Día de la semana vs Hora)")
            if 'Dia Semana' in df.columns and 'Hora Dia' in df.columns:
                heatmap_data = df.groupby(['Dia Semana', 'Hora Dia']).size().reset_index(name='Tickets')
                days_order = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
                heatmap_data['Dia Semana'] = pd.Categorical(heatmap_data['Dia Semana'], categories=days_order, ordered=True)
                heatmap_data = heatmap_data.sort_values('Dia Semana')
                
                if not heatmap_data.empty:
                    fig_heat = px.density_heatmap(heatmap_data, x='Hora Dia', y='Dia Semana', z='Tickets', color_continuous_scale='Blues')
                    fig_heat.update_layout(plot_bgcolor='rgba(0,0,0,0)', yaxis={'categoryorder':'array', 'categoryarray':days_order[::-1]})
                    st.plotly_chart(fig_heat, use_container_width=True)
                else:
                    st.info("No hay datos de fecha para el heatmap.")

        st.divider()

        # Fila 4: Rendimiento de Agentes y Estados
        col_chart3, col_chart4 = st.columns(2)
        with col_chart3:
            st.subheader("Rendimiento por Agente (Tickets y Tiempo)")
            agg_dict = {'Tickets': ('Clave de incidencia', 'count')}
            if 'Tiempo Resolucion (Hrs)' in df.columns:
                agg_dict['T_Resolucion_Prom_Hrs'] = ('Tiempo Resolucion (Hrs)', 'mean')
                
            agent_stats = df.groupby('Agente Final').agg(**agg_dict).reset_index().sort_values('Tickets', ascending=False).head(10)
            
            fig_agents = px.bar(agent_stats, x='Agente Final', y='Tickets', text='Tickets', color_discrete_sequence=['#ffab00'])
            fig_agents.update_layout(plot_bgcolor='rgba(0,0,0,0)')
            st.plotly_chart(fig_agents, use_container_width=True)
            
            if 'T_Resolucion_Prom_Hrs' in agent_stats.columns:
                agent_stats['Tiempo Promedio'] = agent_stats['T_Resolucion_Prom_Hrs'].apply(format_time)
                agent_stats = agent_stats.drop(columns=['T_Resolucion_Prom_Hrs'])
            
            st.dataframe(agent_stats, use_container_width=True, hide_index=True)
            
        with col_chart4:
            st.subheader("Distribución por Estado")
            estado_counts = df['Estado'].value_counts().reset_index()
            estado_counts.columns = ['Estado', 'Tickets']
            fig_estado = px.pie(estado_counts, values='Tickets', names='Estado', hole=0.4, color_discrete_sequence=px.colors.qualitative.Pastel)
            st.plotly_chart(fig_estado, use_container_width=True)

        st.divider()

        # Fila 5: Creadores Principales (Pantalla Completa)
        st.subheader("Principales Creadores / Clientes (Top 15)")
        st.markdown("Visualización extendida de los usuarios que más reportan incidencias.")
        creadores = df['Creador'].value_counts().head(15).reset_index()
        creadores.columns = ['Creador', 'Tickets']
        fig_creadores = px.bar(creadores, x='Tickets', y='Creador', orientation='h', color_discrete_sequence=['#ff991f'], height=600)
        fig_creadores.update_layout(yaxis={'categoryorder':'total ascending'}, plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_creadores, use_container_width=True)

        st.divider()

        # Fila 6: SLA y Complejidad por Prioridad
        st.subheader("SLA y Complejidad por Prioridad")
        if 'Prioridad' in df.columns:
            agg_dict_prio = {'Interacciones_Prom': ('Interacciones', 'mean')}
            if 'Tiempo Resolucion (Hrs)' in df.columns:
                agg_dict_prio['T_Resolucion_Prom_Hrs'] = ('Tiempo Resolucion (Hrs)', 'mean')
                
            prio_stats = df.groupby('Prioridad').agg(**agg_dict_prio).reset_index()
            
            if 'Interacciones_Prom' in prio_stats.columns:
                prio_stats['Interacciones_Prom'] = prio_stats['Interacciones_Prom'].round(1)
                
            if 'T_Resolucion_Prom_Hrs' in prio_stats.columns:
                prio_stats['Tiempo Promedio'] = prio_stats['T_Resolucion_Prom_Hrs'].apply(format_time)
                prio_stats = prio_stats.drop(columns=['T_Resolucion_Prom_Hrs'])
                
            st.dataframe(prio_stats, use_container_width=True, hide_index=True)
            
    with tab2:
        st.header("Análisis de Frecuencia y Agrupación de Temas")
        st.markdown("*Nota: La categoría **'Otros'** agrupa a todos los tickets cuyo asunto no contiene palabras clave comunes de TI. Intenta ser más descriptivo en los resúmenes de Jira para reducir este grupo.*")
        
        # Mapa de colores constante para las categorías
        color_map = {
            "Sistemas Académicos": "#0052cc",
            "Plataformas Virtuales": "#36b37e",
            "Cuentas y Accesos": "#ff991f",
            "Hardware/Redes": "#ff5630",
            "Gestión Administrativa/Reportes": "#6554c0",
            "Soporte Usuarios/Docentes": "#00b8d9",
            "Infraestructura/Servidores": "#403294",
            "Otros": "#8993a4"
        }
        
        col_cat1, col_cat2 = st.columns(2)
        with col_cat1:
            st.subheader("Tickets por Categoría")
            cat_counts = df['Categoría Tema'].value_counts().reset_index()
            cat_counts.columns = ['Categoría Tema', 'Tickets']
            fig_cat = px.bar(cat_counts, x='Categoría Tema', y='Tickets', color='Categoría Tema', color_discrete_map=color_map)
            fig_cat.update_layout(plot_bgcolor='rgba(0,0,0,0)', showlegend=False)
            st.plotly_chart(fig_cat, use_container_width=True)
            
        with col_cat2:
            st.subheader("Tiempo Promedio por Categoría")
            if 'Tiempo Resolucion (Hrs)' in df.columns:
                cat_time = df.groupby('Categoría Tema')['Tiempo Resolucion (Hrs)'].mean().reset_index()
                cat_time['Tiempo Formateado'] = cat_time['Tiempo Resolucion (Hrs)'].apply(format_time)
                fig_cat2 = px.bar(cat_time, x='Categoría Tema', y='Tiempo Resolucion (Hrs)', text='Tiempo Formateado', color='Categoría Tema', color_discrete_map=color_map)
                fig_cat2.update_layout(plot_bgcolor='rgba(0,0,0,0)', showlegend=False)
                st.plotly_chart(fig_cat2, use_container_width=True)
            else:
                st.info("No hay datos de tiempo.")
                
        # Glosario / Compendio
        with st.expander("📖 Compendio: Descripción de Términos (Reglas de Agrupación)", expanded=True):
            st.markdown("""
            - **Sistemas Académicos:** Tickets sobre *SIGAV, convalidaciones, SAP, matrículas.*
            - **Plataformas Virtuales:** Problemas con *Moodle, Canvas, UVM, aulas virtuales.*
            - **Cuentas y Accesos:** *Reseteo de contraseñas, correos, acceso a Zoom u Office.*
            - **Hardware/Redes:** *Soporte técnico de red, internet, wifi, impresoras, monitores.*
            - **Gestión Administrativa/Reportes:** Solicitudes de *extracción de datos, informes, listados, excel, certificados.*
            - **Soporte Usuarios/Docentes:** Procesos de *planillas, contratos, altas o bajas de profesores/alumnos.*
            - **Infraestructura/Servidores:** Problemas mayores como *caída de VPN, DNS, firewalls, errores 500.*
            - **Otros:** Tickets con títulos genéricos ("Ayuda", "Error") que no encajan en reglas establecidas.
            """)
            
        st.divider()
        
        # Nueva Gráfica Segmentada de Demanda Diaria
        st.subheader("Picos de Demanda (Días del Mes) Segmentado por Temas")
        if 'Dia Mes' in df.columns:
            day_cat_counts = df.groupby(['Dia Mes', 'Categoría Tema']).size().reset_index(name='Tickets')
            if not day_cat_counts.empty:
                fig_days_cat = px.bar(day_cat_counts, x='Dia Mes', y='Tickets', color='Categoría Tema', color_discrete_map=color_map, barmode='stack')
                fig_days_cat.update_xaxes(tickmode='linear', dtick=2)
                fig_days_cat.update_layout(plot_bgcolor='rgba(0,0,0,0)', xaxis_title="Día del Mes")
                st.plotly_chart(fig_days_cat, use_container_width=True)
            else:
                st.info("No hay datos de fecha para contar los días.")
        
        st.divider()
        
        # Nueva Tabla: Principales Creadores vs Temas
        st.subheader("Relación: Top Creadores y sus Temas Frecuentes")
        top_creators = df['Creador'].value_counts().head(15).index.tolist()
        df_top_creators = df[df['Creador'].isin(top_creators)]
        
        # Obtener el tema más frecuente por creador
        creator_topics = df_top_creators.groupby('Creador')['Categoría Tema'].agg(lambda x: x.mode()[0] if not x.mode().empty else "Desconocido").reset_index()
        creator_counts = df_top_creators['Creador'].value_counts().reset_index()
        creator_counts.columns = ['Creador', 'Total Tickets']
        
        creator_summary = pd.merge(creator_counts, creator_topics, on='Creador')
        creator_summary.columns = ['Creador / Cliente', 'Total Tickets', 'Tema Principal que Solicita']
        st.dataframe(creator_summary, use_container_width=True, hide_index=True)
        
        st.divider()

        st.markdown("**Sub-Temas: Extracción matemática de palabras clave más comunes**")
        if 'Resumen' in df.columns:
            top_words = get_top_keywords(df, 'Resumen', top_n=15)
            if top_words:
                words_df = pd.DataFrame(top_words, columns=['Palabra Clave (Sub-Tema)', 'Frecuencia'])
                col_t1, col_t2 = st.columns([1, 2])
                with col_t1:
                    st.dataframe(words_df, use_container_width=True, hide_index=True)
                with col_t2:
                    fig3 = px.bar(words_df, x='Frecuencia', y='Palabra Clave (Sub-Tema)', orientation='h', color_discrete_sequence=['#6554c0'])
                    fig3.update_layout(yaxis={'categoryorder':'total ascending'}, plot_bgcolor='rgba(0,0,0,0)')
                    st.plotly_chart(fig3, use_container_width=True)
            else:
                st.info("No hay suficientes datos de texto para extraer temas.")

        st.divider()
        
        # Fila Especial: Tickets Históricos (Movido desde Tab 1)
        st.subheader("Histórico Crítico: Tickets de Mayor Duración")
        st.markdown("Muestra los tickets que han tomado (o llevan tomando) varios meses en resolverse.")
        if 'Fecha Creada' in df.columns:
            now = pd.Timestamp.now()
            # Calcular Días Activo para ordenar (usa Fecha Resuelta o la fecha actual si no está resuelto)
            df['Dias_Activo_Num'] = df.apply(lambda r: 
                (r['Fecha Resuelta'] - r['Fecha Creada']).total_seconds()/86400 if pd.notna(r['Fecha Resuelta']) 
                else (now - r['Fecha Creada']).total_seconds()/86400, axis=1)
                
            historicos = df[['Clave de incidencia', 'Resumen', 'Estado', 'Agente Final', 'Creada', 'Dias_Activo_Num']].copy()
            historicos = historicos.dropna(subset=['Dias_Activo_Num']).sort_values('Dias_Activo_Num', ascending=False).head(15)
            
            historicos['Tiempo Transcurrido'] = historicos['Dias_Activo_Num'].round(1).astype(str) + " días"
            historicos = historicos.drop(columns=['Dias_Activo_Num'])
            historicos.columns = ['Ticket', 'Resumen', 'Estado', 'Asignado', 'Fecha Creación', 'Tiempo Transcurrido']
            st.dataframe(historicos, use_container_width=True, hide_index=True)
                
    with tab3:
        st.header("💬 Asistente Jira (Motor RAG)")
        st.markdown("Consulta tu historial. La IA usará RAG para buscar la respuesta exacta en los tickets y citar la fuente, evitando alucinaciones.")
        
        if st.session_state.vectordb is None:
            st.warning("⚠️ Debes hacer clic en **'Inicializar Motor IA (Indexar DB)'** en la barra lateral para activar el chat.")
        else:
            # Historial de chat
            for msg in st.session_state.chat_history:
                with st.chat_message(msg["role"]):
                    st.markdown(msg["content"])
            
            # Input
            prompt = st.chat_input("Ej: ¿Cómo solucionamos el problema de credenciales de SIGAV la última vez?")
            if prompt:
                st.session_state.chat_history.append({"role": "user", "content": prompt})
                with st.chat_message("user"):
                    st.markdown(prompt)
                    
                with st.chat_message("assistant"):
                    with st.spinner("Buscando en la base de datos vectorial de tickets..."):
                        try:
                            llm_provider_str = "Gemini (Cloud)" if "Gemini" in llm_provider else ("Groq (Cloud - Llama/Gemma)" if "Groq" in llm_provider else "Ollama (Local)")
                            llm = get_llm(llm_provider_str, api_key, model_name)
                            
                            answer, sources = ask_rag(st.session_state.vectordb, llm, prompt)
                            
                            st.markdown(answer)
                            
                            with st.expander("Ver Fuentes Originales (Tickets recuperados)"):
                                for i, doc in enumerate(sources):
                                    st.markdown(f"**Fuente {i+1} | Ticket: {doc.metadata.get('ticket_id', 'N/A')} | Atendido por: {doc.metadata.get('agente', 'N/A')}**")
                                    st.info(doc.page_content[:400] + "...\n\n")
                                    
                            st.session_state.chat_history.append({"role": "assistant", "content": answer})
                        except Exception as e:
                            st.error(f"Error del modelo: {str(e)}. Verifica tu API Key o que Ollama esté corriendo.")

else:
    st.info("👈 Por favor, carga tu archivo CSV en la barra lateral para comenzar.")
