import os, time, hmac, hashlib, base64, json, sqlite3, uuid
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Depends, Header
from pydantic import BaseModel

# --- Config ---
DG_DB_PATH = os.getenv("DG_DB_PATH", os.path.join(os.path.dirname(__file__), "dungeongate.sqlite3"))
DG_SECRET  = os.getenv("DG_SECRET", "dev-secret-change-me")  # set in docker-compose for real deployments
DG_TOKEN_TTL_SECONDS = int(os.getenv("DG_TOKEN_TTL_SECONDS", str(60 * 60 * 12)))  # 12h
VALID_ROLES = {"admin", "dm", "player"}

router = APIRouter(prefix="/auth", tags=["auth"])

def _db() -> sqlite3.Connection:
    con = sqlite3.connect(DG_DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def _ensure_col(con: sqlite3.Connection, table: str, col: str, ddl: str) -> None:
    cols = [r["name"] for r in con.execute(f"PRAGMA table_info({table})").fetchall()]
    if col not in cols:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")

def _init_db() -> None:
    con = _db()
    try:
        con.execute("""
        CREATE TABLE IF NOT EXISTS dg_users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT NOT NULL UNIQUE,
          role TEXT NOT NULL,
          pw_hash TEXT NOT NULL,
          session_id TEXT NOT NULL
          -- character_name added via ALTER for existing DBs
        );
        """)
        _ensure_col(con, "dg_users", "character_name", "character_name TEXT")
        con.commit()
    finally:
        con.close()

def _b64url_encode(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode("utf-8").rstrip("=")

def _b64url_decode(s: str) -> bytes:
    pad = "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode((s + pad).encode("utf-8"))

def _hash_password(password: str, salt: Optional[bytes] = None, iters: int = 200_000) -> str:
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters, dklen=32)
    return f"pbkdf2_sha256${iters}${_b64url_encode(salt)}${_b64url_encode(dk)}"

def _verify_password(password: str, stored: str) -> bool:
    try:
        algo, iters_s, salt_b64, hash_b64 = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        iters = int(iters_s)
        salt = _b64url_decode(salt_b64)
        expected = _b64url_decode(hash_b64)
        got = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters, dklen=32)
        return hmac.compare_digest(got, expected)
    except Exception:
        return False

def _sign(payload_b64: str) -> str:
    mac = hmac.new(DG_SECRET.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).digest()
    return _b64url_encode(mac)

def make_token(payload: Dict[str, Any]) -> str:
    p = dict(payload)
    p["exp"] = int(time.time()) + DG_TOKEN_TTL_SECONDS
    payload_b64 = _b64url_encode(json.dumps(p, separators=(",", ":")).encode("utf-8"))
    sig_b64 = _sign(payload_b64)
    return f"dg.{payload_b64}.{sig_b64}"

def verify_token(token: str) -> Dict[str, Any]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            raise ValueError("bad token format")
        _, payload_b64, sig_b64 = parts
        if not hmac.compare_digest(_sign(payload_b64), sig_b64):
            raise ValueError("bad signature")
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            raise ValueError("expired")
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

def _get_user_by_username(username: str) -> Optional[sqlite3.Row]:
    con = _db()
    try:
        cur = con.execute("SELECT * FROM dg_users WHERE username = ?", (username,))
        return cur.fetchone()
    finally:
        con.close()

def _get_user_by_id(uid: int) -> Optional[sqlite3.Row]:
    con = _db()
    try:
        cur = con.execute("SELECT * FROM dg_users WHERE id = ?", (uid,))
        return cur.fetchone()
    finally:
        con.close()

def _update_session(uid: int, session_id: str) -> None:
    con = _db()
    try:
        con.execute("UPDATE dg_users SET session_id = ? WHERE id = ?", (session_id, uid))
        con.commit()
    finally:
        con.close()

def _create_user(username: str, password: str, role: str, character_name: Optional[str]) -> Dict[str, Any]:
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Use: {sorted(VALID_ROLES)}")
    if not username or len(username) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters")
    if not password or len(password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters")

    cn = (character_name or "").strip()
    con = _db()
    try:
        pw_hash = _hash_password(password)
        session_id = uuid.uuid4().hex
        con.execute(
            "INSERT INTO dg_users (username, role, pw_hash, session_id, character_name) VALUES (?, ?, ?, ?, ?)",
            (username, role, pw_hash, session_id, cn),
        )
        con.commit()
        row = con.execute("SELECT id, username, role, character_name FROM dg_users WHERE username = ?", (username,)).fetchone()
        return dict(row)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Username already exists")
    finally:
        con.close()

def _seed_if_empty() -> None:
    con = _db()
    try:
        n = con.execute("SELECT COUNT(*) AS c FROM dg_users").fetchone()["c"]
        if n and int(n) > 0:
            return
    finally:
        con.close()

    _create_user("admin", "admin1974", "admin", "")
    _create_user("dm", "dm1974", "dm", "")
    _create_user("player1", "player1974", "player", "Fighter One")

_init_db()
_seed_if_empty()

class LoginIn(BaseModel):
    username: str
    password: str

class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str
    character_name: str = ""

def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.split(" ", 1)[1].strip()
    payload = verify_token(token)

    uid = int(payload.get("uid", 0))
    sid = str(payload.get("sid", ""))
    user = _get_user_by_id(uid)
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if user["session_id"] != sid:
        raise HTTPException(status_code=401, detail="Session replaced (logged in elsewhere)")

    return {
        "id": int(user["id"]),
        "username": str(user["username"]),
        "role": str(user["role"]),
        "character_name": str(user["character_name"] or ""),
        "session_id": str(user["session_id"]),
    }

def require_roles(roles: List[str]):
    def _dep(u: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if u["role"] not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return u
    return _dep

@router.post("/login", response_model=LoginOut)
def login(inp: LoginIn):
    user = _get_user_by_username(inp.username)
    if not user or not _verify_password(inp.password, user["pw_hash"]):
        raise HTTPException(status_code=401, detail="Bad username or password")

    new_sid = uuid.uuid4().hex
    _update_session(int(user["id"]), new_sid)

    token = make_token({
        "uid": int(user["id"]),
        "username": str(user["username"]),
        "role": str(user["role"]),
        "sid": new_sid,
        "character_name": str(user["character_name"] or ""),
    })
    return LoginOut(
        access_token=token,
        username=str(user["username"]),
        role=str(user["role"]),
        character_name=str(user["character_name"] or ""),
    )

@router.get("/me")
def me(u: Dict[str, Any] = Depends(get_current_user)):
    return {
        "id": u["id"],
        "username": u["username"],
        "role": u["role"],
        "character_name": u["character_name"],
        "session_id": u["session_id"],
    }

@router.post("/logout")
def logout(u: Dict[str, Any] = Depends(get_current_user)):
    _update_session(int(u["id"]), uuid.uuid4().hex)
    return {"ok": True}

class CreateUserIn(BaseModel):
    username: str
    password: str
    role: str
    character_name: Optional[str] = ""

@router.get("/users")
def list_users(_u: Dict[str, Any] = Depends(require_roles(["admin"]))):
    con = _db()
    try:
        rows = con.execute("SELECT id, username, role, character_name FROM dg_users ORDER BY role, username").fetchall()
        return {"users": [dict(r) for r in rows]}
    finally:
        con.close()

@router.post("/users")
def create_user(inp: CreateUserIn, _u: Dict[str, Any] = Depends(require_roles(["admin"]))):
    created = _create_user(inp.username, inp.password, inp.role, inp.character_name)
    return {"user": created}