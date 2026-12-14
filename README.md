# Agente de investigación en Agno

Proyecto didáctico para demostrar búsqueda web, scraping, base de conocimiento, API de agentes y sesiones con UI propia y login.

## Requisitos y ejecución (PowerShell)

Instala Python 3.11+, crea una clave de Gemini en Google AI Studio y ejecuta:

```powershell
cd outputs/agno-clase
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python app.py
```

En `.env`, configura `GEMINI_API_KEY`, `APP_PASSWORD` y `OS_SECURITY_KEY`. Abre http://127.0.0.1:7777. La UI permite registrar usuarios, iniciar sesión, conversar, abrir el historial, renombrar y eliminar sesiones, y cargar documentos TXT, MD o PDF. En la primera ejecución se crea el usuario `javier` con la contraseña `APP_PASSWORD` para conservar el acceso anterior. AgentOS expone su OpenAPI en `/os/docs`.

## Qué demuestra

- Agente Agno en `agent.py`, con `WebSearchTools` y `Newspaper4kTools`.
- Recuperación semántica de documentos con ChromaDB y persistencia de sesiones en SQLite.
- UI propia: `static/index.html`, login por cookie HttpOnly y llamadas autenticadas al API.
- Endpoint de runs y API de sesiones de AgentOS.
- Ingesta de documentos desde la biblioteca o con `python ingest.py`.

Los usuarios se guardan en SQLite con contraseñas derivadas mediante PBKDF2. Las sesiones de conversación se asocian a cada usuario. No pongas claves reales en código ni compartas el `.env`.

## Fuentes oficiales

- [Agno: Agents as API](https://docs.agno.com/tutorials/agents-as-api)
- [Agno: Using the API](https://docs.agno.com/agent-os/using-the-api)
- [Agno: Web Search](https://docs.agno.com/tools/toolkits/search/websearch)
- [Agno: Newspaper4k](https://docs.agno.com/tools/toolkits/web-scrape/newspaper4k)
- [Agno: Security and Auth](https://docs.agno.com/agent-os/security/overview)


## Conectar Gemini

El agente usa Gemini 3.1 Flash-Lite y Gemini Embedding 2, mediante el SDK nativo de Google, que conserva las firmas de las llamadas a herramientas. No necesitas una clave de OpenAI. Entra a /config y guarda tu clave de Google AI Studio. La colección de Chroma para Gemini es independiente; vuelve a indexar tus documentos con ingest.py si ya habías cargado documentos con otro modelo de embeddings.

## Base vectorial y pruebas

ChromaDB persiste en `data/chroma/`. Los documentos se dividen en fragmentos de 1000 caracteres con solapamiento de 150 y se convierten en embeddings Gemini de 3072 dimensiones. Para volver a indexar los archivos de `knowledge_docs/`, ejecuta `python ingest.py`. La colección activa contiene 10 fragmentos de los documentos de prueba y una consulta semántica recuperó pasajes del PDF correspondiente.

Pruebas realizadas: registro, login, ejecución de un run, lista de sesiones, historial, renombrado, eliminación e indexación.

