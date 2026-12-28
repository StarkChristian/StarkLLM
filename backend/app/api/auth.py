import time
import math
from datetime import datetime, timedelta, timezone
from typing import Optional
import hashlib
import hmac
import os
import secrets
import threading
import unicodedata
from collections import OrderedDict, deque

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import jwt
from jwt import PyJWTError
from passlib.context import CryptContext
from pydantic import BaseModel, Field, field_validator

from app.core import app_auth, netguard, request_account
from app.core.names import may_be_new, name_key, stored_form
from app.core.app_auth import require_app
from app.core.config import settings
from app.core.protection import ProtectionLocked, protection
from app.db.session import get_db
from app.db.models import EndedSession, User, Workspace
from app.services import answer_persona

router = APIRouter()

try:
    _test_ctx = CryptContext(schemes=["argon2", "pbkdf2_sha256"], deprecated="auto")
    _test_ctx.hash("test")
    pwd_context = _test_ctx
except Exception:
    pwd_context = CryptContext(schemes=["pbkdf2_sha256", "argon2"], deprecated="auto")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")

# Pydantic schemas
class UserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=6, max_length=72)

    @field_validator("username")
    @classmethod
    def _clean_username(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Username must not be blank")
        return v


def _find_user(db: Session, username: str):
    """The account of a name: the exact name first (two accounts of an older version can be alike), else the only one
    that differs in case, else the only one with the same name_key."""
    typed = (username or "").strip()
    exact = db.query(User).filter(User.username.in_([username or "", typed])).order_by(User.id).first()
    if exact is not None:
        return exact
    names = db.query(User.id, User.username).all()
    for key in (lambda n: unicodedata.normalize("NFC", (n or "").strip()).casefold(), name_key):
        wanted = key(typed)
        same = [uid for uid, name in names if wanted and key(name) == wanted]
        if same:
            return db.query(User).filter(User.id == same[0]).first() if len(same) == 1 else None
    return None

class Token(BaseModel):
    access_token: str
    token_type: str

class UserResponse(BaseModel):
    id: int
    username: str
    profile_context: Optional[str] = None
    custom_instructions: Optional[str] = None
    answer_language: Optional[str] = None
    call_me: Optional[str] = None
    default_model: Optional[str] = None
    temperature: Optional[float] = None
    top_p: Optional[float] = None
    max_tokens: Optional[int] = None
    is_admin: Optional[bool] = None  # only in /me: the settings show backup and restore to the administrator only
    has_password: Optional[bool] = None  # only in /me: false for the "local" account until a password is chosen

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def session_token(user, expires_delta: Optional[timedelta] = None, **extra) -> str:
    """A session of an account. It names the account's password (password_tag), so a new password ends it."""
    return create_access_token({"sub": user.username, "pw": password_tag(user), **extra},
                               expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))

def unverified_claims(token: str) -> dict:
    """The claims of a session without checking its signature: only for reading after a check, or to allow less."""
    return jwt.decode(token, options={"verify_signature": False})

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
    return encoded_jwt

def _record_active_session(user: User):
    """
    Persists the most recent authenticated user session to disk so the
    launcher endpoint knows which user to associate mapped folders with.
    """
    try:
        import os
        import json
        session_data = {
            "user_id": user.id,
            "username": user.username,
            "timestamp": datetime.utcnow().isoformat()
        }
        for base_dir in ["/app/data", "data"]:
            if os.path.exists(base_dir):
                target_file = os.path.join(base_dir, "active_session.json")
                with open(target_file, "w", encoding="utf-8") as f:
                    json.dump(session_data, f)
                break
    except Exception:
        pass


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except PyJWTError:
        raise credentials_exception
        
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    # every session ends when the account's password changes. Sessions of versions before 2.7.1 do not name the
    # password; they run out by themselves (7 days) unless the password has been changed since.
    tagged = payload.get("pw")
    if tagged is None and payload.get("kind") != PHONE_KIND:
        # with a published example key anybody can make such a session, so it counts for nothing
        if password_state(user) == 1 or not app_auth.available():
            raise credentials_exception
    elif not hmac.compare_digest(str(tagged or "").encode(), password_tag(user).encode()):
        raise credentials_exception

    if db.get(EndedSession, _digest(token)) is not None:
        raise credentials_exception
    # the file of the last signed-in account is written when someone signs in, not by every request of any account
    request_account.set_account(user.id)
    return user


def _digest(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


# One person on their own PC should not have to sign up. The desktop app knows the engine's SECRET_KEY (it creates it)
# and asks for a session with a request only it can make (core/app_auth.py); the backend then signs in the "local" user.
# When other accounts exist it keeps working as long as "local" has no password of its own; with a password, the normal
# login is used.
LOCAL_USERNAME = "local"
PHONE_KIND = "phone"
PHONE_SESSION_DAYS = 90   # the desktop app renews it while the phone is used (desktop/phone-keep.js)


DOCKER_ACCOUNTS = ("Accounts are created in the StarkLLM window on this computer. Without the desktop app, use this command: "
                   "docker compose exec backend python -m app.create_account NAME")
EXAMPLE_KEY = ("This engine runs with a published example key: set a SECRET_KEY of its own (docs/docker.md), or use this "
               "command: docker compose exec backend python -m app.create_account NAME")
LOCAL_FIRST = "First choose a password for the account \"local\" of this computer."
LOCAL_FIRST_DOCKER = LOCAL_FIRST + " Without the desktop app, use this command: docker compose exec backend python -m app.local_password"
INVISIBLE_NAME = "The name contains characters that cannot be seen. Please type it without them."
_accounts = threading.Lock()   # one new account at a time


def password_tag(user) -> str:
    """Changes with the account's password (a phone's session names it; a new password ends that session)."""
    return hmac.new(settings.SECRET_KEY.encode(), (user.hashed_password or "").encode(), hashlib.sha256).hexdigest()[:24]


def _of_password(hashed: str) -> str:
    return hashlib.sha256((hashed or "").encode()).hexdigest()


def password_state(user):
    """1: the account has a password its person chose. 0: none yet. None: not known (made by 2.7.0 or older). "None yet"
    counts for the password it was written down for: another one was chosen in an older version, between two starts of
    this one."""
    if user.own_password != 0:
        return user.own_password
    if not user.own_password_for:
        return None
    return 0 if hmac.compare_digest(user.own_password_for, _of_password(user.hashed_password)) else 1


def native_engine() -> bool:
    """The engine without Docker: it runs on the PC itself with the user's rights (serve_native.py says so)."""
    return os.getenv("STARKLLM_NATIVE_ENGINE", "").strip() == "1"


async def from_desktop_app(request: Request) -> bool:
    """Dependency: whether the desktop app on this PC itself makes this request (core/app_auth.py)."""
    return app_auth.verify(request.headers.get("x-starkllm-app", ""), request.method, request.url.path,
                           await request.body()) is not None


def require_desktop_app(app_calls: bool = Depends(from_desktop_app)) -> None:
    """Without Docker: only the desktop app on this PC."""
    if native_engine() and not app_calls:
        raise HTTPException(status_code=403, detail="This can only be done in the StarkLLM window on this computer.")


def may_register(app_calls: bool = Depends(from_desktop_app), authorization: str = Header(default=""),
                 db: Session = Depends(get_db)) -> None:
    """Who may create an account: the desktop app on this PC (its login page) or the administrator's own session.
    Docker without the desktop app: the command `python -m app.create_account` in the container, which also makes the
    first account. Only an engine with the published example key that already has accounts lets its web UI do it."""
    if app_calls:
        return
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and token.strip():
        from app.api.system import is_admin  # app.api.system imports this module
        user = get_current_user(token=token.strip(), db=db)
        if is_admin(user, db) and not is_phone_session(authorization):
            return
    if native_engine():
        raise HTTPException(status_code=403, detail="Accounts are created in the StarkLLM window on this computer.")
    if app_auth.available():
        raise HTTPException(status_code=403, detail=DOCKER_ACCOUNTS)
    if db.query(User.id).first() is None:
        raise HTTPException(status_code=403, detail=EXAMPLE_KEY)


def is_phone_session(authorization: str) -> bool:
    """Whether an Authorization header holds the session of a phone. Only ever used to allow less."""
    try:
        return unverified_claims((authorization or "").partition(" ")[2].strip()).get("kind") == PHONE_KIND
    except PyJWTError:
        return False


class DesktopSession(BaseModel):
    again: bool = False   # the app is running and its session was refused (a restored backup), not the start of the app


@router.post("/desktop-session", response_model=Token)
def desktop_session(req: Optional[DesktopSession] = None, _app=Depends(require_app), db: Session = Depends(get_db)):
    with _accounts:
        return _desktop_session(db, again=bool(req and req.again))


def _desktop_session(db: Session, again: bool = False):
    if again:
        # only an account that is known to have no password: one with a password, or one that was signed out of, signs in
        if protection.locked:
            raise ProtectionLocked("StarkLLM is locked: the key for your protected data has not been unlocked.")
        local = db.query(User).filter(User.username == LOCAL_USERNAME).first()
        if local is None or password_state(local) != 0:
            raise HTTPException(status_code=409, detail="This account has a password; sign in.")
    users = db.query(User).limit(2).all()
    if not users:
        hashed = get_password_hash(secrets.token_urlsafe(32))
        user = User(username=LOCAL_USERNAME, name_key=LOCAL_USERNAME, hashed_password=hashed, own_password=0, own_password_for=_of_password(hashed))
        db.add(user)
        db.commit()
        db.refresh(user)
    elif len(users) == 1 and users[0].username == LOCAL_USERNAME:
        user = users[0]
    else:
        # with other accounts: as long as "local" has no password to sign in with
        user = db.query(User).filter(User.username == LOCAL_USERNAME).first()
        if user is None or password_state(user) != 0:   # empty (made by 2.7.0 or older): not known, so as with a password
            raise HTTPException(status_code=409, detail="Accounts exist on this computer; sign in.")
    _record_active_session(user)
    return {"access_token": session_token(user), "token_type": "bearer"}


@router.post("/phone-session", response_model=Token)
def phone_session(_app=Depends(require_app), current_user: User = Depends(get_current_user)):
    """The session of a paired phone (Settings > Phone). Only the desktop app on this PC asks for it, with
    the account's own session of the window, or with the phone's session it renews; the phone never sees it. It
    lasts 90 days (renewed while the phone is used) and ends with a new password."""
    token = session_token(current_user, timedelta(days=PHONE_SESSION_DAYS), kind=PHONE_KIND)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/register", response_model=UserResponse, dependencies=[Depends(may_register)])
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    with _accounts:
        return _register(user_in, db)


def _register(user_in: UserCreate, db: Session):
    # a second account ends the sign-in without a password of "local" unless it is known to have none (desktop_session):
    # an account of 2.7.0 or older gets a password first
    users = db.query(User).limit(2).all()
    if len(users) == 1 and users[0].username == LOCAL_USERNAME and password_state(users[0]) is None:
        raise HTTPException(status_code=409, detail=LOCAL_FIRST if native_engine() else LOCAL_FIRST_DOCKER)
    # a new name: one form of each letter, and nothing that cannot be seen but the half-space of Persian and Arabic words
    name = stored_form(user_in.username)
    wanted = name_key(name)
    if not may_be_new(name):
        raise HTTPException(status_code=400, detail=INVISIBLE_NAME)
    if wanted == LOCAL_USERNAME:
        raise HTTPException(status_code=400, detail="This username is reserved")
    if any(name_key(other) == wanted for (other,) in db.query(User.username).all()):
        raise HTTPException(status_code=400, detail="Username already registered")

    new_user = User(username=name, name_key=wanted, hashed_password=get_password_hash(user_in.password), own_password=1)
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:   # another process created it at the same moment (index ux_users_name_key)
        db.rollback()
        raise HTTPException(status_code=400, detail="Username already registered")
    db.refresh(new_user)

    # MIGRATION: If this is the FIRST user, assign all orphaned workspaces to them
    user_count = db.query(User).count()
    if user_count == 1:
        orphaned_workspaces = db.query(Workspace).filter(Workspace.user_id == None).all()
        for ws in orphaned_workspaces:
            ws.user_id = new_user.id
        db.commit()

    _record_active_session(new_user)
    return new_user

# Wrong passwords of an account: the first ones cost nothing, then each one waits, at most a minute (nobody is locked out
# for longer). In memory, for this start of the engine. Accounts that exist are kept apart from names that do not: there
# are only as many of them as there are accounts, so names that do not exist can never push an account out of the table.
# Names that do not exist share a bounded table that drops its oldest entry when full. Over all names together, wrong
# passwords are limited per minute too: past that, a name that already had a wrong password waits until the minute is over.
FREE_TRIES, LONGEST_WAIT, TRIES_FORGOTTEN = 5, 60, 15 * 60
UNKNOWN_NAMES_KEPT, WRONG_PER_MINUTE = 2000, 60
_wrong: dict = {}             # account id -> (how many, when the last one was)
_unknown: "OrderedDict[str, tuple]" = OrderedDict()   # name that does not exist -> (how many, when the last one was)
_recent: deque = deque()      # when the wrong passwords of the last minute were, all names together
_tries_lock = threading.Lock()


def _table(key: str):
    return _unknown if key.startswith("name ") else _wrong


def _forget_tries() -> None:
    with _tries_lock:
        _wrong.clear()
        _unknown.clear()
        _recent.clear()


def _wait_for(key: str) -> int:
    now = time.monotonic()
    with _tries_lock:
        n, last = _table(key).get(key, (0, 0.0))
        while _recent and now - _recent[0] >= 60:
            _recent.popleft()
        busy = _recent[0] + 60 - now if n and len(_recent) >= WRONG_PER_MINUTE else 0
    own = last + min(LONGEST_WAIT, 2 ** (n - FREE_TRIES)) - now if n >= FREE_TRIES else 0
    return max(0, math.ceil(max(own, busy)))


def _wrong_password(key: str) -> None:
    now = time.monotonic()
    with _tries_lock:
        for table in (_wrong, _unknown):
            for k in [k for k, (_, last) in table.items() if now - last > TRIES_FORGOTTEN]:
                del table[k]
        table = _table(key)
        n = table.pop(key, (0, 0.0))[0]
        while table is _unknown and len(_unknown) >= UNKNOWN_NAMES_KEPT:
            _unknown.popitem(last=False)
        table[key] = (n + 1, now)
        _recent.append(now)
        while len(_recent) > 4 * WRONG_PER_MINUTE:
            _recent.popleft()


@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = _find_user(db, form_data.username)
    tries = str(user.id) if user else "name " + name_key(form_data.username)[:80]
    wait = _wait_for(tries)
    if wait:
        raise HTTPException(status_code=429, detail=f"Too many wrong passwords. Please wait {wait} seconds.", headers={"Retry-After": str(wait)})
    if not user or not verify_password(form_data.password, user.hashed_password):
        _wrong_password(tries)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    with _tries_lock:
        _table(tries).pop(tries, None)
    _record_active_session(user)
    return {"access_token": session_token(user), "token_type": "bearer"}

@router.post("/logout")
def logout(token: str = Depends(oauth2_scheme), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Signing out ends this session on the engine too. The account "local" without a password has nothing to sign out of:
    the desktop app signs it in again with the same session."""
    if current_user.username == LOCAL_USERNAME and password_state(current_user) == 0:
        return {"ok": True, "ended": False}
    from app.services import cloud_keys, search_keys
    cloud_keys.forget(current_user.id)   # the desktop app hands them over again after the next sign-in
    search_keys.forget(current_user.id)
    now = int(datetime.utcnow().replace(tzinfo=timezone.utc).timestamp())
    ends = int(unverified_claims(token).get("exp") or now + 366 * 86400)
    db.query(EndedSession).filter(EndedSession.ends < now).delete()
    if db.get(EndedSession, _digest(token)) is None:
        db.add(EndedSession(digest=_digest(token), ends=ends))
    db.commit()
    return {"ok": True, "ended": True}


@router.get("/me", response_model=UserResponse)
def read_users_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.api.system import is_admin  # app.api.system imports this module
    fields = {name: getattr(current_user, name, None) for name in UserResponse.model_fields
              if name not in ("is_admin", "has_password")}
    return UserResponse(**fields, is_admin=is_admin(current_user, db), has_password=not _no_password_yet(current_user))

def _no_password_yet(user) -> bool:
    """The "local" account signs in with the desktop app's key until a password is chosen for it (accounts of 2.7.0
    and older do not say whether that happened: they may choose one once without the old one)."""
    state = password_state(user)
    return state == 0 or (state is None and user.username == LOCAL_USERNAME)


class ChangePasswordRequest(BaseModel):
    new_password: str = Field(..., min_length=6, max_length=72)
    current_password: str = Field(default="", max_length=72)

class UpdateInstructionsRequest(BaseModel):
    """Only what is sent changes: the card "Keep this for all chats?" sends one value (services/answer_persona.py)."""
    profile_context: Optional[str] = Field(None, max_length=answer_persona.TEXT_LIMIT)
    custom_instructions: Optional[str] = Field(None, max_length=answer_persona.TEXT_LIMIT)
    answer_language: Optional[str] = Field(None, max_length=10)   # "" or None: the language of the question
    call_me: Optional[str] = Field(None, max_length=answer_persona.CALL_ME_LIMIT)

@router.put("/instructions", response_model=UserResponse)
def update_instructions(
    req: UpdateInstructionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    sent = req.model_dump(exclude_unset=True)
    try:
        if "answer_language" in sent:
            sent["answer_language"] = answer_persona.clean_language(sent["answer_language"])
    except ValueError:
        raise HTTPException(status_code=422, detail="unknown_language")
    if "call_me" in sent:
        sent["call_me"] = answer_persona.clean_call_me(sent["call_me"])
    for name, value in sent.items():
        setattr(current_user, name, value)
    db.commit()
    db.refresh(current_user)
    return current_user

class RuleOfferRequest(BaseModel):
    message: str = Field("", max_length=8000)

@router.post("/rule-offer")
def rule_offer(req: RuleOfferRequest, current_user: User = Depends(get_current_user)):
    """What a chat message sets for all chats ("always answer in Persian", "call me ..."): the card under the answer
    asks "Keep this for all chats?". Nothing is saved here."""
    return {"offers": answer_persona.offers(req.message, current_user)}

class UpdateGenerationSettingsRequest(BaseModel):
    default_model: Optional[str] = Field(None, max_length=200)
    temperature: Optional[float] = Field(None, ge=0.0, le=2.0)
    top_p: Optional[float] = Field(None, ge=0.0, le=1.0)
    max_tokens: Optional[int] = Field(None, ge=1, le=131072)

@router.put("/generation-settings", response_model=UserResponse)
def update_generation_settings(
    req: UpdateGenerationSettingsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Saves the values the request names; a value it leaves out stays as it is (the Model Hub sends only the model,
    Settings sends all four). A value sent as null is cleared."""
    for field in ("default_model", "temperature", "top_p", "max_tokens"):
        if field in req.model_fields_set:
            setattr(current_user, field, getattr(req, field))
    db.commit()
    db.refresh(current_user)
    return current_user

@router.post("/change-password")
def change_password(
    req: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if netguard.is_phone_request():
        raise HTTPException(status_code=403, detail="This can only be done in the StarkLLM window on this computer.")
    if not _no_password_yet(current_user) and not verify_password(req.current_password, current_user.hashed_password):
        raise HTTPException(status_code=403, detail="The current password is not correct.")
    current_user.hashed_password = get_password_hash(req.new_password)
    current_user.own_password = 1
    db.commit()
    db.refresh(current_user)
    # what other programs were given with the old password ends with it
    from app.services import connections_service
    connections_service.delete_keys_of(current_user.id)
    # the sessions of before have ended; this window gets a new one
    return {"detail": "Password changed successfully", "access_token": session_token(current_user), "token_type": "bearer"}

