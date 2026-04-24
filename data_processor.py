import pandas as pd
import re

def clean_jira_text(text):
    if not isinstance(text, str):
        return ""
    # Remover tags de color de Jira
    text = re.sub(r'\{color[^}]*\}', '', text)
    # Remover tags de imágenes
    text = re.sub(r'\![^\!]+\!', '', text)
    # Remover bloques adf (json crudo que jira exporta a veces)
    text = re.sub(r'\{adf\}.*?\{adf\}', '', text, flags=re.DOTALL)
    # Limpiar links [Text|url] a solo Text
    text = re.sub(r'\[([^|]+)\|[^\]]+\]', r'\1', text)
    # Limpiar adjuntos [^archivo.ext]
    text = re.sub(r'\[\^[^\]]+\]', '', text)
    # Quitar multiples lineas vacias
    text = "\n".join([line for line in text.splitlines() if line.strip()])
    return text.strip()

def process_csv(filepath):
    # Leer el archivo, forzando todas las columnas como string por ahora
    df = pd.read_csv(filepath, dtype=str)
    
    # Las columnas de comentarios varían de "Comentario" a "14° Comentario"
    comment_cols = [c for c in df.columns if 'Comentario' in c]
    
    def merge_comments(row):
        comments = []
        for col in comment_cols:
            val = row.get(col)
            if pd.notna(val) and str(val).strip():
                cleaned = clean_jira_text(str(val))
                if cleaned:
                    comments.append(cleaned)
        return "\n\n---\n\n".join(comments)

    if 'Descripción' in df.columns:
        df['Descripción Limpia'] = df['Descripción'].apply(clean_jira_text)
    else:
        df['Descripción Limpia'] = ""
        
    df['Historial Comentarios'] = df.apply(merge_comments, axis=1)
    
    # Calcular Interacciones
    def count_interactions(row):
        count = 0
        for col in comment_cols:
            val = row.get(col)
            if pd.notna(val) and str(val).strip():
                count += 1
        return count
    df['Interacciones'] = df.apply(count_interactions, axis=1)
    
    # Texto unificado para la búsqueda semántica
    df['Texto Completo'] = "Ticket: " + df['Clave de incidencia'].fillna('N/A') + "\n" + \
                           "Asunto: " + df['Resumen'].fillna('') + "\n" + \
                           "Descripción: " + df['Descripción Limpia'] + "\n" + \
                           "Historial de Comentarios:\n" + df['Historial Comentarios']
                           
    # Parsear Fechas (Jira Español: 22/abr/26 12:58 PM)
    def parse_jira_date(series):
        month_map = {
            'ene': 'Jan', 'feb': 'Feb', 'mar': 'Mar', 'abr': 'Apr',
            'may': 'May', 'jun': 'Jun', 'jul': 'Jul', 'ago': 'Aug',
            'sep': 'Sep', 'oct': 'Oct', 'nov': 'Nov', 'dic': 'Dec'
        }
        def replace_month(val):
            if pd.isna(val) or str(val).strip() == '': return None
            val_str = str(val).lower()
            for spa, eng in month_map.items():
                if f"/{spa}/" in val_str:
                    val_str = val_str.replace(f"/{spa}/", f"/{eng}/")
                    break
            return val_str
        return pd.to_datetime(series.apply(replace_month), errors='coerce')

    if 'Creada' in df.columns:
        df['Fecha Creada'] = parse_jira_date(df['Creada'])
        df['Periodo'] = df['Fecha Creada'].dt.strftime('%y-%m').fillna("Desconocido")
        df['Dia Semana'] = df['Fecha Creada'].dt.day_name()
        df['Hora Dia'] = df['Fecha Creada'].dt.hour
        df['Dia Mes'] = df['Fecha Creada'].dt.day
    else:
        df['Periodo'] = 'Desconocido'
        df['Fecha Creada'] = pd.NaT

    if 'Resuelta' in df.columns:
        df['Fecha Resuelta'] = parse_jira_date(df['Resuelta'])
        df['Tiempo Resolucion (Hrs)'] = (df['Fecha Resuelta'] - df['Fecha Creada']).dt.total_seconds() / 3600.0
    else:
        df['Tiempo Resolucion (Hrs)'] = None

    # Fecha de primera respuesta
    col_first_response = [c for c in df.columns if 'First Response' in c or 'Primera Respuesta' in c]
    if col_first_response:
        df['Fecha Primera Respuesta'] = parse_jira_date(df[col_first_response[0]])
        df['Tiempo Respuesta (Hrs)'] = (df['Fecha Primera Respuesta'] - df['Fecha Creada']).dt.total_seconds() / 3600.0
    else:
        df['Tiempo Respuesta (Hrs)'] = None
        
    # Unificar quién atendió el ticket
    cols_atendido = [c for c in df.columns if 'Atendido por' in c]
    def get_assignee(row):
        for c in cols_atendido:
            if pd.notna(row.get(c)) and str(row.get(c)).strip() != '':
                return str(row.get(c)).strip()
        if 'Responsable' in df.columns and pd.notna(row.get('Responsable')):
            return row['Responsable']
        return "Sin Asignar"
        
    if cols_atendido:
        df['Agente Final'] = df.apply(get_assignee, axis=1)
    else:
        df['Agente Final'] = 'Desconocido'
        
    # Agrupación de Temas (Categoría Tema)
    def categorize_topic(resumen):
        if pd.isna(resumen): return "Otros"
        text = str(resumen).lower()
        if any(kw in text for kw in ['sigav', 'convalida', 'sap', 'matricula', 'académico']):
            return "Sistemas Académicos"
        if any(kw in text for kw in ['moodle', 'canvas', 'uvm', 'aula virtual', 'campus']):
            return "Plataformas Virtuales"
        if any(kw in text for kw in ['correo', 'contraseña', 'acceso', 'clave', 'zoom', 'office']):
            return "Cuentas y Accesos"
        if any(kw in text for kw in ['red', 'internet', 'wifi', 'impresora', 'pantalla', 'teclado']):
            return "Hardware/Redes"
        if any(kw in text for kw in ['reporte', 'informe', 'listado', 'base de datos', 'excel', 'certificado', 'constancia', 'data']):
            return "Gestión Administrativa/Reportes"
        if any(kw in text for kw in ['docente', 'profesor', 'alumno', 'planilla', 'alta', 'baja', 'contrato']):
            return "Soporte Usuarios/Docentes"
        if any(kw in text for kw in ['servidor', 'vpn', 'dns', 'firewall', 'ssl', 'dominio', 'lentitud', 'error 500', 'caída']):
            return "Infraestructura/Servidores"
        return "Otros"
        
    if 'Resumen' in df.columns:
        df['Categoría Tema'] = df['Resumen'].apply(categorize_topic)
    else:
        df['Categoría Tema'] = "Desconocido"
        
    # Normalizar Creador y Estado
    if 'Creador' not in df.columns: df['Creador'] = "Desconocido"
    if 'Estado' not in df.columns: df['Estado'] = "Desconocido"
    if 'Prioridad' not in df.columns: df['Prioridad'] = "Media"

    return df

def get_top_keywords(df, column, top_n=10):
    from sklearn.feature_extraction.text import CountVectorizer
    # Stop words basicos en español
    stop_words = ["el", "la", "los", "las", "un", "una", "unos", "unas", "al", "del", 
                  "lo", "le", "y", "e", "o", "u", "de", "a", "en", "que", "es", "por", 
                  "para", "con", "no", "una", "su", "te", "se", "me", "nos", "como", "más"]
    
    vec = CountVectorizer(stop_words=stop_words, ngram_range=(1,2), max_features=top_n*2)
    text_data = df[column].dropna().tolist()
    if not text_data:
        return []
    X = vec.fit_transform(text_data)
    words = vec.get_feature_names_out()
    freqs = X.sum(axis=0).A1
    word_freq = list(zip(words, freqs))
    word_freq = sorted(word_freq, key=lambda x: x[1], reverse=True)
    return word_freq[:top_n]
