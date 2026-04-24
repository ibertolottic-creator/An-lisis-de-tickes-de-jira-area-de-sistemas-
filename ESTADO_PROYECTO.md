# Estado del Proyecto: Dashboard Jira Sistemas

**Última Actualización:** Abril 2026
**Fase Actual:** Fase 3 (Estabilización Analítica y UI Avanzada) Completada.

---

## 🟢 Hitos Completados (Implementado y en Producción)

1. **Infraestructura Base (Completado):**
   - Integración exitosa de Streamlit como motor de renderizado.
   - Entorno virtual configurado en Python 3.13 con dependencias bloqueadas.

2. **Motor ETL y Parseo de Datos (Completado):**
   - Resolución de conflictos con formatos de fecha hispanos exportados desde Jira (`22/abr/26`).
   - Generación dinámica de métricas de SLA (Tiempo de Resolución, Tiempo de Respuesta, Interacciones).
   - Cálculos matemáticos tolerantes a fallos (manejo de columnas ausentes para CSVs antiguos).

3. **Dashboard Ejecutivo - UI & UX (Completado):**
   - **Métricas Globales:** Filtro maestro por Mes, Tiempos convertidos a formato amigable (Días/Horas).
   - **Análisis de Capacidad:** Flujo histórico de Entradas vs Salidas, Heatmap de horas pico, Picos de demanda diarios.
   - **Rendimiento de Equipo:** Gráficos de agentes top, distribución de estados y cumplimiento de SLAs por prioridad.

4. **Explorador y Agrupador de Temas (Completado):**
   - Implementación de 8 dimensiones automáticas de categorización de problemas (Hardware, Plataformas Virtuales, Accesos, etc.).
   - Gráfica segmentada apilada (Días del mes x Color de Categoría).
   - Generación de tablas de relación: "Top Creadores vs Tema Principal Solicitado".
   - Alerta temprana de "Tickets de Mayor Duración" (Histórico crítico de cuellos de botella).

5. **Asistente IA (Completado):**
   - Integración funcional con la API de Groq (Modelo rápido Llama 3.1 8B).
   - Prompting diseñado para evitar alucinaciones respondiendo en base al contexto del CSV cargado.

---

## 🟡 Tareas Pendientes / Roadmap (Próximos Pasos)

1. **Conexión Directa API Jira (Fase 4):**
   - **Problema Actual:** El flujo requiere que el usuario descargue y suba manualmente el CSV.
   - **Objetivo:** Implementar Oauth2 / Basic Auth con la API REST de Jira para extracción automatizada en tiempo real.

2. **Reportes Automáticos PDF:**
   - **Objetivo:** Añadir un botón de "Exportar a PDF" que capture el Dashboard y genere un reporte gerencial listo para enviar por correo.

3. **Refinamiento de NLP en Temas (Opcional):**
   - Evolucionar el categorizador actual (basado en reglas/palabras clave) a un modelo real de clasificación de texto Zero-Shot para reducir aún más la bolsa de "Otros".

---

## 🔴 Riesgos y Limitaciones Actuales
- **Dependencia Estructural del CSV:** Si Jira cambia el idioma de exportación o el nombre de las cabeceras principales (ej. "Creada", "Resuelta", "Resumen"), el motor ETL `data_processor.py` fallará y requerirá un mapeo actualizado.
- **Cuota de API:** El Chatbot depende de la API gratuita de Groq, sujeta a límites de RPM (Peticiones por Minuto).
