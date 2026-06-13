import os
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
import re

import jwt
from argon2 import PasswordHasher
from fastapi import FastAPI, HTTPException, Depends
from dg_auth import router as auth_router
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from livekit import api as lkapi
from livekit.api import AccessToken, VideoGrants
from livekit.protocol.room import MuteRoomTrackRequest
from livekit.protocol.room import RoomParticipantIdentity
from livekit.protocol.room import ListParticipantsRequest


# -----------------------------
# Settings
# -----------------------------
def _req(name: str) -> str:
    v = os.getenv(name)
    if not v:
        raise RuntimeError(f"Missing required env var: {name}")
    return v


DG_ENV = os.getenv("DG_ENV", "dev")
DG_DB_PATH = os.getenv("DG_DB_PATH", "/dg/data/db/dungeongate.sqlite")
DG_JWT_SECRET = _req("DG_JWT_SECRET")
DG_CORS_ORIGINS = os.getenv("DG_CORS_ORIGINS", "http://localhost:3000").split(",")

LIVEKIT_API_KEY = _req("LIVEKIT_API_KEY")
LIVEKIT_API_SECRET = _req("LIVEKIT_API_SECRET")
LIVEKIT_HOST = os.getenv("LIVEKIT_HOST", "http://livekit:7880")
LIVEKIT_WS_URL = os.getenv("LIVEKIT_WS_URL", "ws://localhost:7880")

ph = PasswordHasher()


# -----------------------------
# DB
# -----------------------------
def db() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DG_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DG_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db() -> None:
    conn = db()
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY,
            room_name TEXT NOT NULL UNIQUE,
            session_name TEXT NOT NULL,
            campaign TEXT,
            status TEXT NOT NULL,
            expected_players INTEGER NOT NULL,
            created_by TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(created_by) REFERENCES users(id)
        );
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS participants (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            role TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE
        );
        """
    )

    cur.execute("CREATE INDEX IF NOT EXISTS idx_participants_session ON participants(session_id);")
    conn.commit()
    conn.close()


# -----------------------------
# Auth / JWT
# -----------------------------
bearer = HTTPBearer(auto_error=False)


class UserCtx(BaseModel):
    id: str
    username: str
    role: str


def issue_token(u: UserCtx) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": u.id,
        "username": u.username,
        "role": u.role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=12)).timestamp()),
    }
    return jwt.encode(payload, DG_JWT_SECRET, algorithm="HS256")


def require_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> UserCtx:
    if not creds:
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        payload = jwt.decode(creds.credentials, DG_JWT_SECRET, algorithms=["HS256"])
        return UserCtx(id=payload["sub"], username=payload["username"], role=payload["role"])
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid/expired token")


def require_role(*roles: str):
    def _inner(u: UserCtx = Depends(require_user)) -> UserCtx:
        if u.role not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return u
    return _inner


def get_user_by_username(username: str) -> Optional[sqlite3.Row]:
    conn = db()
    row = conn.execute("SELECT * FROM users WHERE username=? AND active=1", (username,)).fetchone()
    conn.close()
    return row


def any_admin_exists() -> bool:
    conn = db()
    row = conn.execute("SELECT 1 FROM users WHERE role='admin' AND active=1 LIMIT 1").fetchone()
    conn.close()
    return row is not None


def upsert_user(username: str, password: str, role: str) -> None:
    conn = db()
    cur = conn.cursor()

    existing = cur.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    pw_hash = ph.hash(password)
    now = datetime.now(timezone.utc).isoformat()

    if existing:
        cur.execute(
            "UPDATE users SET password_hash=?, role=?, active=1 WHERE username=?",
            (pw_hash, role, username),
        )
    else:
        cur.execute(
            "INSERT INTO users (id, username, password_hash, role, created_at, active) VALUES (?,?,?,?,?,1)",
            (str(uuid.uuid4()), username, pw_hash, role, now),
        )

    conn.commit()
    conn.close()


# -----------------------------
# LiveKit helpers (tokens + room service)
# -----------------------------
def build_join_token(identity: str, name: str, room_name: str, is_admin: bool) -> str:
    grants = VideoGrants(
        room_join=True,
        room=room_name,
        # Voice-only: only allow publishing microphone (no camera/screenshare).
        can_publish_sources=["microphone"],
        can_subscribe=True,
        room_admin=is_admin,
    )
    token = (
        AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(name)
        .with_grants(grants)
    )
    return token.to_jwt()


async def lk_room():
    # Uses LIVEKIT_HOST, LIVEKIT_API_KEY, LIVEKIT_API_SECRET from env
    # (we set LIVEKIT_HOST in app.env; LIVEKIT_API_* already present)
    os.environ["LIVEKIT_URL"] = LIVEKIT_HOST
    os.environ["LIVEKIT_API_KEY"] = LIVEKIT_API_KEY
    os.environ["LIVEKIT_API_SECRET"] = LIVEKIT_API_SECRET
    return lkapi.LiveKitAPI()


# -----------------------------
# API Models
# -----------------------------
class BootstrapReq(BaseModel):
    admin_password: str = Field(min_length=4)


class LoginReq(BaseModel):
    username: str
    password: str


class TokenResp(BaseModel):
    token: str
    role: str
    username: str


class SetCredsReq(BaseModel):
    dm_password: str = Field(min_length=4)
    player_password: str = Field(min_length=4)


class CreateSessionReq(BaseModel):
    session_name: str = Field(min_length=1, max_length=80)
    campaign: Optional[str] = Field(default=None, max_length=120)
    expected_players: int = Field(default=6, ge=1, le=8)
    dm_display_name: str = Field(default="DM", min_length=1, max_length=40)


class CreateSessionResp(BaseModel):
    session_id: str
    room_name: str
    dm_participant_id: str


class JoinSessionReq(BaseModel):
    session_id: str
    player_display_name: str = Field(min_length=1, max_length=40)


class JoinSessionResp(BaseModel):
    session_id: str
    room_name: str
    participant_id: str


class OpenSession(BaseModel):
    session_id: str
    session_name: str
    campaign: Optional[str]
    expected_players: int


class VoiceTokenReq(BaseModel):
    session_id: str
    participant_id: str


class VoiceTokenResp(BaseModel):
    livekit_ws_url: str
    room_name: str
    participant_id: str
    display_name: str
    token: str


class MuteReq(BaseModel):
    session_id: str
    target_participant_id: str
    muted: bool


class ParticipantOut(BaseModel):
    id: str
    display_name: str
    role: str
    created_at: str


# -----------------------------
# App
# -----------------------------
app = FastAPI(title="DungeonGate API", version="0.1.0")

app.include_router(auth_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=DG_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/health")
def health():
    return {"ok": True, "env": DG_ENV}


@app.post("/auth/bootstrap")
def bootstrap(req: BootstrapReq):
    # One-time: if no admin exists, create admin user with username 'admin'
    if any_admin_exists():
        raise HTTPException(status_code=409, detail="Admin already initialized")
    upsert_user("admin", req.admin_password, "admin")
    return {"ok": True, "message": "Admin initialized (username: admin)"}


@app.post("/auth/login", response_model=TokenResp)
def login(req: LoginReq):
    # DG_ALIAS_LOGIN: allow DM1/player2 aliases
    # Accept convenience usernames but authenticate against stored buckets: admin/dm/player
    raw_u = (req.username or '').strip()
    u = raw_u.lower()
    # DM, DM1, DM2... (case-insensitive) -> dm
    if re.fullmatch(r'dm\d*', u):
        req = LoginReq(username='dm', password=req.password)
    # player, player1, player2... -> player
    elif re.fullmatch(r'player\d*', u):
        req = LoginReq(username='player', password=req.password)

    row = get_user_by_username(req.username)
    if not row:
        raise HTTPException(status_code=401, detail="Bad username/password")
    try:
        ph.verify(row["password_hash"], req.password)
    except Exception:
        raise HTTPException(status_code=401, detail="Bad username/password")
    u = UserCtx(id=row["id"], username=row["username"], role=row["role"])
    return TokenResp(token=issue_token(u), role=u.role, username=u.username)


@app.post("/admin/set-credentials")
def set_credentials(req: SetCredsReq, u: UserCtx = Depends(require_role("admin"))):
    # Fixed usernames (admin controls passwords)
    upsert_user("dm", req.dm_password, "dm")
    upsert_user("player", req.player_password, "player")
    return {"ok": True, "message": "DM + Player credentials updated"}


@app.get("/sessions/open", response_model=List[OpenSession])
def list_open_sessions(u: UserCtx = Depends(require_user)):
    conn = db()
    rows = conn.execute(
        "SELECT id, session_name, campaign, expected_players FROM sessions WHERE status='open' ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [
        OpenSession(
            session_id=r["id"],
            session_name=r["session_name"],
            campaign=r["campaign"],
            expected_players=r["expected_players"],
        )
        for r in rows
    ]


@app.post("/sessions/create", response_model=CreateSessionResp)
def create_session(req: CreateSessionReq, u: UserCtx = Depends(require_role("dm"))):
    session_id = str(uuid.uuid4())
    room_name = f"dg_{session_id.replace('-', '')[:12]}"
    now = datetime.now(timezone.utc).isoformat()

    dm_pid = str(uuid.uuid4())

    conn = db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO sessions (id, room_name, session_name, campaign, status, expected_players, created_by, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (session_id, room_name, req.session_name, req.campaign, "open", req.expected_players, u.id, now),
    )
    cur.execute(
        "INSERT INTO participants (id, session_id, display_name, role, created_at) VALUES (?,?,?,?,?)",
        (dm_pid, session_id, req.dm_display_name, "dm", now),
    )
    conn.commit()
    conn.close()

    return CreateSessionResp(session_id=session_id, room_name=room_name, dm_participant_id=dm_pid)


@app.post("/sessions/join", response_model=JoinSessionResp)
def join_session(req: JoinSessionReq, u: UserCtx = Depends(require_role("player"))):
    conn = db()
    sess = conn.execute("SELECT id, room_name, status FROM sessions WHERE id=?", (req.session_id,)).fetchone()
    if not sess:
        conn.close()
        raise HTTPException(status_code=404, detail="Session not found")
    if sess["status"] != "open":
        conn.close()
        raise HTTPException(status_code=409, detail="Session is not open")

    pid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        "INSERT INTO participants (id, session_id, display_name, role, created_at) VALUES (?,?,?,?,?)",
        (pid, req.session_id, req.player_display_name, "player", now),
    )
    conn.commit()
    conn.close()

    return JoinSessionResp(session_id=req.session_id, room_name=sess["room_name"], participant_id=pid)


@app.get("/sessions/{session_id}/participants", response_model=List[ParticipantOut])
def list_participants(session_id: str, u: UserCtx = Depends(require_user)):
    conn = db()
    rows = conn.execute(
        "SELECT id, display_name, role, created_at FROM participants WHERE session_id=? ORDER BY created_at ASC",
        (session_id,),
    ).fetchall()
    conn.close()
    return [ParticipantOut(**dict(r)) for r in rows]


@app.post("/voice/token", response_model=VoiceTokenResp)
def voice_token(req: VoiceTokenReq, u: UserCtx = Depends(require_user)):
    conn = db()
    sess = conn.execute("SELECT id, room_name FROM sessions WHERE id=?", (req.session_id,)).fetchone()
    part = conn.execute(
        "SELECT id, display_name, role FROM participants WHERE id=? AND session_id=?",
        (req.participant_id, req.session_id),
    ).fetchone()
    conn.close()

    if not sess or not part:
        raise HTTPException(status_code=404, detail="Session/participant not found")

    # Role alignment
    if u.role == "dm" and part["role"] != "dm":
        raise HTTPException(status_code=403, detail="DM can only mint token for DM participant")
    if u.role == "player" and part["role"] != "player":
        raise HTTPException(status_code=403, detail="Player can only mint token for player participant")
    # admin can mint for anyone

    is_room_admin = (part["role"] in ("dm",)) or (u.role == "admin")
    token = build_join_token(
        identity=part["id"],  # identity = participant_id (stable + unique)
        name=part["display_name"],
        room_name=sess["room_name"],
        is_admin=is_room_admin,
    )

    return VoiceTokenResp(
        livekit_ws_url=LIVEKIT_WS_URL,
        room_name=sess["room_name"],
        participant_id=part["id"],
        display_name=part["display_name"],
        token=token,
    )


@app.post("/voice/mute")
async def mute(req: MuteReq, u: UserCtx = Depends(require_role("dm", "admin"))):
    # DM/Admin can mute/unmute a participant's published mic track.
    conn = db()
    sess = conn.execute("SELECT room_name FROM sessions WHERE id=?", (req.session_id,)).fetchone()
    target = conn.execute(
        "SELECT id, role FROM participants WHERE id=? AND session_id=?",
        (req.target_participant_id, req.session_id),
    ).fetchone()
    conn.close()

    if not sess or not target:
        raise HTTPException(status_code=404, detail="Session/participant not found")

    room_name = sess["room_name"]
    identity = target["id"]

    api = await lk_room()
    async with api:
        try:
            # Get participant to find mic track SID
            info = await api.room.get_participant(RoomParticipantIdentity(room=room_name, identity=identity))
            tracks = getattr(info, "tracks", []) or []

            mic_sid = None
            for t in tracks:
                # TrackInfo fields vary; we try common ones safely.
                ttype = str(getattr(t, "type", "")).lower()
                source = str(getattr(t, "source", "")).lower()
                if "audio" in ttype or "microphone" in source:
                    mic_sid = getattr(t, "sid", None)
                    if mic_sid:
                        break

            # If we can't detect audio specifically, fall back to first track sid (voice-only publishes mic only).
            if not mic_sid and tracks:
                mic_sid = getattr(tracks[0], "sid", None)

            if not mic_sid:
                raise HTTPException(status_code=409, detail="No published mic track found for participant")

            await api.room.mute_published_track(
                MuteRoomTrackRequest(room=room_name, identity=identity, track_sid=mic_sid, muted=req.muted)
            )
        except Exception as e:
            # Log the specific error or raise with more contextual information
            raise HTTPException(status_code=500, detail=f"Error during mute operation: {str(e)}")

    return {"ok": True, "muted": req.muted, "participant_id": identity}
