"""UI con login y proxy autenticado para AgentOS."""
import os
import secrets
import sqlite3
import hashlib
import hmac
from pathlib import Path

import httpx
from dotenv import load_dotenv, set_key
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse, RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

load_dotenv()
from agent import app as agentos_app
ROOT = Path(__file__).parent
DOCS = ROOT / "knowledge_docs"
DOCS.mkdir(exist_ok=True)
STATIC = ROOT / "static"
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
USERS_DB = ROOT / "data" / "users.db"
USERS_DB.parent.mkdir(exist_ok=True)
with sqlite3.connect(USERS_DB) as conn:
    conn.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL)")
    if APP_PASSWORD and not conn.execute("SELECT 1 FROM users WHERE username='javier'").fetchone():
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", APP_PASSWORD.encode(), salt, 300000)
        conn.execute("INSERT INTO users VALUES (?, ?, ?)", ("javier", salt, digest))
try:
    with sqlite3.connect(ROOT / "data" / "agno.db") as conn:
        conn.execute("UPDATE agno_sessions SET user_id='javier' WHERE user_id IS NULL")
except sqlite3.OperationalError:
    pass
API_KEY = os.environ.get("OS_SECURITY_KEY", "")
BASE_URL = "http://127.0.0.1:7777/os"
if not APP_PASSWORD or not API_KEY:
    raise RuntimeError("Configura APP_PASSWORD y OS_SECURITY_KEY en .env")

app = FastAPI(title="Agente de investigación")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("APP_SESSION_SECRET") or secrets.token_urlsafe(48),
    same_site="lax",
    https_only=False,
)
app.mount("/os", agentos_app)

def logged_in(request: Request):
    if not request.session.get("user"):
        raise HTTPException(status_code=401, detail="Inicia sesión")

@app.get("/config")
async def configuration(request: Request):
    if not request.session.get("user"):
        return RedirectResponse("/?next=config", status_code=303)
    return FileResponse(STATIC / "config.html")

@app.post("/api/config/key")
async def configure_key(request: Request):
    logged_in(request)
    if request.headers.get("origin") != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Origen de solicitud no permitido")
    data = await request.json()
    key = str(data.get("key", "")).strip()
    if len(key) < 20 or any(c.isspace() for c in key):
        raise HTTPException(400, "Pega una clave de API válida de Gemini")
    from agent import GEMINI_MODEL
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            check = await client.get(f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}",
                                     headers={"x-goog-api-key": key})
        if check.status_code != 200:
            raise HTTPException(400, "Google no aceptó la clave o no permite acceder al modelo. Revisa la clave de Gemini y los permisos del proyecto.")
    except httpx.HTTPError:
        raise HTTPException(502, "No se pudo conectar con Google. Inténtalo otra vez.")
    set_key(str(ROOT / ".env"), "GEMINI_API_KEY", key)
    os.environ["GEMINI_API_KEY"] = key
    from agent import agent, knowledge
    agent.model.api_key = key
    agent.model.client = None
    embedder = knowledge.vector_db.embedder
    embedder.api_key = key
    embedder.gemini_client = None
    return {"ok": True}

@app.get("/")
async def home(request: Request):
    return FileResponse(STATIC / ("index.html" if request.session.get("user") else "login.html"))

@app.post("/api/register")
async def register(request: Request):
    data = await request.json()
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))
    if not (3 <= len(username) <= 32 and username.replace("_", "").isalnum() and len(password) >= 8):
        raise HTTPException(400, "Usuario de 3 a 32 caracteres y contraseña de al menos 8 caracteres")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 300000)
    try:
        with sqlite3.connect(USERS_DB) as conn:
            conn.execute("INSERT INTO users VALUES (?, ?, ?)", (username, salt, digest))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "El usuario ya existe")
    request.session.clear()
    request.session["user"] = username
    return {"ok": True, "username": username}

@app.get("/style.css")
async def styles():
    return FileResponse(STATIC / "style.css")

@app.get("/ui.js")
async def script():
    return FileResponse(STATIC / "ui.js")

@app.post("/api/login")
async def login(request: Request):
    data = await request.json()
    username = str(data.get("username", "")).strip().lower()
    with sqlite3.connect(USERS_DB) as conn:
        row = conn.execute("SELECT salt, digest FROM users WHERE username=?", (username,)).fetchone()
    password = str(data.get("password", ""))
    if not row or not hmac.compare_digest(hashlib.pbkdf2_hmac("sha256", password.encode(), row[0], 300000), row[1]):
        raise HTTPException(status_code=401, detail="Contraseña incorrecta")
    request.session.clear()
    request.session["user"] = username
    return {"ok": True}

@app.get("/api/me")
async def me(request: Request):
    logged_in(request)
    return {"username": request.session["user"]}

@app.post("/api/logout")
async def logout(request: Request):
    request.session.clear()
    return {"ok": True}

@app.api_route("/api/os/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    logged_in(request)
    username = request.session["user"]
    params = dict(request.query_params)
    if path.startswith("sessions"):
        params["user_id"] = username
        pieces = path.split("/")
        if len(pieces) > 1 and pieces[1] not in {"search", "filter-schema"}:
            with sqlite3.connect(ROOT / "data" / "agno.db") as conn:
                owner = conn.execute("SELECT user_id FROM agno_sessions WHERE session_id=?", (pieces[1],)).fetchone()
            if not owner or owner[0] != username:
                raise HTTPException(404, "Sesión no encontrada")
    body = await request.body()
    if path == "agents/investigador/runs":
        from urllib.parse import parse_qs, urlencode
        form = {k: v[-1] for k, v in parse_qs(body.decode()).items()}
        form["user_id"] = username
        if form.get("session_id"):
            with sqlite3.connect(ROOT / "data" / "agno.db") as conn:
                owner = conn.execute("SELECT user_id FROM agno_sessions WHERE session_id=?", (form["session_id"],)).fetchone()
            if not owner or owner[0] != username:
                raise HTTPException(404, "Sesión no encontrada")
        body = urlencode(form).encode()
    headers = {"Authorization": f"Bearer {API_KEY}",
               "Content-Type": request.headers.get("content-type", "application/json"),
               "Accept": request.headers.get("accept", "application/json")}
    client = httpx.AsyncClient(timeout=180)
    upstream = await client.send(
        client.build_request(request.method, f"{BASE_URL}/{path}",
                             params=params, content=body,
                             headers=headers),
        stream=True,
    )
    if "text/event-stream" in upstream.headers.get("content-type", ""):
        async def events():
            try:
                async for chunk in upstream.aiter_raw():
                    yield chunk
            finally:
                await upstream.aclose()
                await client.aclose()
        return StreamingResponse(events(), status_code=upstream.status_code,
                                 media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    content = await upstream.aread()
    status = upstream.status_code
    content_type = upstream.headers.get("content-type")
    await upstream.aclose()
    await client.aclose()
    return Response(content, status_code=status, media_type=content_type)

@app.post("/api/knowledge/upload")
async def upload(request: Request, file: UploadFile = File(...)):
    logged_in(request)
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf"}:
        raise HTTPException(400, "Solo se aceptan TXT, MD o PDF")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(413, "El archivo supera 10 MB")
    path = DOCS / f"{secrets.token_hex(8)}_{Path(file.filename).name}"
    path.write_bytes(content)
    try:
        from agno.knowledge.reader.pdf_reader import PDFReader
        from agno.knowledge.reader.text_reader import TextReader
        from agno.knowledge.chunking.fixed import FixedSizeChunking
        from agent import knowledge
        chunking = FixedSizeChunking(chunk_size=1000, overlap=150)
        reader = PDFReader(chunking_strategy=chunking) if suffix == ".pdf" else TextReader(chunking_strategy=chunking)
        knowledge.insert(name=Path(file.filename).name, path=str(path), reader=reader)
    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(500, f"No se pudo indexar el documento: {exc}") from exc
    return {"ok": True, "name": Path(file.filename).name}

@app.get("/api/knowledge/status")
async def knowledge_status(request: Request):
    logged_in(request)
    from agent import knowledge
    collection = knowledge.vector_db._client.get_collection("historia_gemini_embedding2")
    return {"collection": collection.name, "fragments": collection.count(),
            "dimensions": 3072}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=7777)
