# Documentación del Proyecto: Dashboard de Análisis de Jira (Sistemas)

## 📌 Visión General
Este proyecto es un **Dashboard Analítico Ejecutivo** construido en Python (Streamlit) diseñado para procesar, limpiar y analizar exportaciones CSV de Jira del área de Sistemas. Su objetivo es transformar datos operativos en bruto en métricas gerenciales, análisis de rendimiento de agentes y descubrimiento de tendencias de soporte técnico.

---

## 🏗️ Arquitectura del Sistema

El sistema sigue una arquitectura modular de tres capas principales:

### 1. Capa de Interfaz y Visualización (`app.py`)
- **Tecnología:** Streamlit + Plotly.
- **Función:** Actúa como el Frontend (Single Page Application). Gestiona el estado de la sesión, la subida de archivos y el renderizado interactivo.
- **Estructura de Vistas:**
  - **Pestaña 1 (Dashboard Métricas):** Visión general, Volumen Entradas vs Resueltos, Tiempos de SLA, Rendimiento de Agentes y Mapas térmicos de demanda.
  - **Pestaña 2 (Explorador de Temas):** Motor de categorización visual, relación de creadores vs temas, histórico crítico de tickets estancados y extracción de palabras clave.
  - **Pestaña 3 (Asistente IA):** Interfaz de chat conversacional.

### 2. Capa ETL y Procesamiento de Datos (`data_processor.py`)
- **Tecnología:** Pandas + Scikit-Learn (TF-IDF).
- **Función:** El "cerebro" matemático. Se encarga de la ingesta de datos brutos de Jira y su transformación.
- **Procesos Clave:**
  - **Parseador de Fechas:** Lógica customizada para normalizar fechas de Jira en formato español (ej. `22/abr/26 12:58 PM`) a objetos DateTime.
  - **Motor de SLA:** Cálculo de Tiempos de Resolución y Primera Respuesta (en horas y días).
  - **Ingeniería de Características:** Extracción de días de la semana, mes, horas y cálculo de tickets "Overdue" (Histórico crítico).
  - **Clasificador Basado en Reglas:** Asignación automática de tickets a 8 macro-categorías (Sistemas Académicos, Infraestructura, etc.) mediante escaneo de palabras clave.

### 3. Capa de Inteligencia Artificial (`rag_engine.py`)
- **Tecnología:** Groq API (Modelo LLaMA 3.1 8B Instant).
- **Función:** Permite al usuario hacer preguntas en lenguaje natural sobre los datos cargados. Traduce la intención del usuario a consultas de Pandas o resúmenes ejecutivos sin alucinaciones matemáticas.

---

## 📊 Reglas de Negocio y Categorización

El sistema categoriza automáticamente los tickets en las siguientes dimensiones:
1. **Sistemas Académicos:** SIGAV, convalidaciones, SAP, matrículas.
2. **Plataformas Virtuales:** Moodle, Canvas, UVM.
3. **Cuentas y Accesos:** Contraseñas, correos, Zoom, Office.
4. **Hardware/Redes:** Soporte físico, red, wifi, impresoras.
5. **Gestión Administrativa/Reportes:** Listados, excel, certificados.
6. **Soporte Usuarios/Docentes:** Planillas, contratos, altas/bajas.
7. **Infraestructura/Servidores:** VPN, DNS, firewalls, errores 500.
8. **Otros:** Tickets sin contexto claro.

---

## 🚀 Instalación y Ejecución

1. **Requisitos previos:**
   - Python 3.13+
   - Archivo `.env` con la variable `GROQ_API_KEY=gsk_...`

2. **Instalación de Entorno:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. **Ejecución del Servidor:**
   ```bash
   streamlit run app.py
   ```
