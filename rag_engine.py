import os
import pandas as pd
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document

def get_embeddings():
    # Modelo local ligero para convertir textos en vectores
    return HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")

def get_llm(provider, api_key=None, model_name=None):
    if provider == "Gemini (Cloud)":
        from langchain_google_genai import ChatGoogleGenerativeAI
        if not api_key:
            raise ValueError("API Key requerida para Gemini")
        # Usamos flash por velocidad
        return ChatGoogleGenerativeAI(model="gemini-1.5-flash", google_api_key=api_key, temperature=0.1)
    elif provider == "Groq (Cloud - Llama/Gemma)":
        from langchain_groq import ChatGroq
        if not api_key:
            raise ValueError("API Key requerida para Groq")
        if not model_name:
            model_name = "llama-3.1-8b-instant"
        return ChatGroq(groq_api_key=api_key, model_name=model_name, temperature=0.1)
    elif provider == "Ollama (Local)":
        from langchain_community.llms import Ollama
        if not model_name:
            model_name = "gemma" 
        return Ollama(model=model_name, temperature=0.1)
    else:
        raise ValueError("Proveedor LLM no soportado")

def load_or_create_vector_db(df=None, persist_directory="./chroma_db"):
    embeddings = get_embeddings()
    
    if df is None:
        # Solo cargar
        if os.path.exists(persist_directory):
            return Chroma(persist_directory=persist_directory, embedding_function=embeddings)
        return None

    # Crear o sobreescribir
    documents = []
    # Limitar a los ultimos 500 tickets si hay miles, para velocidad en demo local
    # (En prod se insertan en batch todos)
    limit = 500
    df_subset = df.head(limit) if len(df) > limit else df
    
    for _, row in df_subset.iterrows():
        text = row.get('Texto Completo', '')
        if pd.isna(text) or not str(text).strip():
            continue
        
        doc = Document(
            page_content=str(text),
            metadata={
                "ticket_id": str(row.get('Clave de incidencia', 'Desconocido')),
                "agente": str(row.get('Agente Final', 'Desconocido'))
            }
        )
        documents.append(doc)
    
    # Forzar recarga creando una colección nueva
    vectordb = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        persist_directory=persist_directory
    )
    # Chroma > 0.4 guarda automaticamente a disco, persist() ya no es requerido pero lo mantenemos por compatibilidad
    try:
        vectordb.persist()
    except AttributeError:
        pass # Para nuevas versiones de chroma
        
    return vectordb

def ask_rag(vectordb, llm, question):
    retriever = vectordb.as_retriever(search_kwargs={'k': 3})
    
    # Recuperar documentos manualmente (compatible con cualquier versión)
    docs = retriever.invoke(question)
    context_text = "\n\n---\n\n".join([doc.page_content for doc in docs])
    
    prompt = f"""Eres un asistente analista de soporte técnico. 
Tu trabajo es responder la pregunta basándote ÚNICAMENTE en el historial de tickets provisto.
REGLAS ESTRICTAS:
1. SIEMPRE cita la clave de incidencia del ticket (ej. SU-11063) de donde sacaste la información.
2. NO INVENTES NOMBRES NI DATOS. Si la información no está en el contexto, di "No encontré información sobre esto en los tickets provistos."
3. Sé directo y útil.

Historial de Tickets (Contexto):
{context_text}

Pregunta del usuario: {question}

Respuesta:"""

    response = llm.invoke(prompt)
    
    # Manejar respuesta si es un objeto AIMessage o string
    result_str = response.content if hasattr(response, 'content') else str(response)
    
    return result_str, docs
