import mimetypes
import unicodedata
import asyncio, contextlib, logging, os, time, uuid
from collections import defaultdict, deque
from typing import Literal
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import ack_link, agent, auth, llm, mcp_server, routes
from .database import make_engine
from .models import AuthToken, CityCentroid, Profile, User, now
from .policy import normalise_allergens
from .services import account, budget, cart, orders

City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Prefs(Strict):
    diet: Diet
    allergens: list[str] = Field(default_factory=list, max_length=20)
    city: City

    @field_validator("allergens")
    @classmethod
    def known(cls, v):
        return sorted(normalise_allergens(v))

class EvalRequest(Prefs):
    budget: int = Field(500, ge=0, le=100_000, strict=True)

class Credentials(Strict):
    email: str = Field(max_length=254, pattern=r"^\s*[^@\s]+@[^@\s]+\.[^@\s]+\s*$")
    password: str = Field(min_length=8, max_length=128)

class Signup(Credentials):
    """Email and password are enough; the rest is collected by onboarding afterwards.
    Placeholders cannot be used to order: preview and place require onboarding and an address."""
    diet: Diet = "veg"
    allergens: list[str] = Field(default_factory=list, max_length=20)
    city: City = "Bengaluru"
    display_name: str = Field("", max_length=80)
    address_line: str = Field("", max_length=300)
    default_budget: int = Field(500, ge=0, le=100_000)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)

    @field_validator("allergens")
    @classmethod
    def known(cls, v):
        return sorted(normalise_allergens(v))

    @field_validator("address_line")
    @classmethod
    def address(cls, v):
        v = v.strip()
        if v and len(v) < 5:
            raise ValueError("Address must be at least 5 characters")
        return v

def clean_name(value, most):
    """Any script is fine. Control characters and markup are not."""
    value = value.strip()
    if len(value) > most or any(c in "<>" or (unicodedata.category(c)[0] == "C" and c not in "\u200c\u200d") for c in value):
        raise ValueError(f"Use up to {most} ordinary characters")
    return value

class DeleteAccount(Strict):
    password: str = Field(min_length=1, max_length=128)

class ProfilePatch(Strict):
    display_name: str = None
    nickname: str | None = None
    greeting_name_preference: Literal["display_name", "nickname"] = None

    @field_validator("display_name")
    @classmethod
    def person_name(cls, v):
        v = clean_name(v, 40)
        if not v:
            raise ValueError("Enter a name")
        return v

    @field_validator("nickname")
    @classmethod
    def short_name(cls, v):
        return clean_name(v or "", 24) or None
    address_line: str = Field(None, min_length=5, max_length=300)
    city: City = None
    diet: Diet = None
    allergens: list[str] = Field(None, max_length=20)
    default_budget: int = Field(None, ge=0, le=100_000)
    latitude: float | None = Field(None, ge=-90, le=90)
    longitude: float | None = Field(None, ge=-180, le=180)
    onboarded: bool = None
    # null turns the limit off. Out-of-range values and decimals are rejected, never clamped.
    order_limit_amount: int | None = Field(None, ge=budget.MIN_ORDER_LIMIT, le=budget.MAX_ORDER_LIMIT, strict=True)

    @field_validator("allergens")
    @classmethod
    def known(cls, v):
        return sorted(normalise_allergens(v))

PROFILE_FIELDS = list(ProfilePatch.model_fields)
bearer = HTTPBearer(auto_error=False)

async def simulate(engine):
    """Run ONE backend process. Guarded updates stop double transitions anyway."""
    interval = int(os.getenv("ORDER_SIMULATOR_INTERVAL_SECONDS", "10"))

    def tick():
        with Session(engine) as s:
            orders.advance(s, interval)
            return orders.has_active(s)

    active, watch_until = True, 0.0  # check once at start for unfinished orders
    while True:
        await asyncio.sleep(1)
        if orders.placed.is_set():
            orders.placed.clear()
            watch_until = time.monotonic() + 30  # covers the order's commit
        if not active and time.monotonic() > watch_until:
            continue
        try:
            active = await asyncio.to_thread(tick)
        except Exception:
            logging.exception("simulator tick failed")

def create_app(engine=None, provider=None):
    engine = engine or make_engine()

    @contextlib.asynccontextmanager
    async def lifespan(_):
        on = os.getenv("ORDER_SIMULATOR_ENABLED", "true") == "true"
        task = asyncio.create_task(simulate(engine)) if on else None
        async with mcp.session_manager.run():
            yield
        if task:
            task.cancel()

    app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
    app.state.engine = engine
    app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["*"],
                       allow_origins=os.getenv("CORS_ALLOWED_ORIGINS", "http://localhost:5173").split(","))
    hits = defaultdict(deque)

    def limit(request: Request):
        # In-memory, per process. Behind a proxy, run uvicorn with --proxy-headers.
        q = hits[(request.client.host, request.url.path)]
        t = time.monotonic()
        while q and t - q[0] > 60:
            q.popleft()
        if len(q) >= int(os.getenv("AUTH_RATE_PER_MINUTE", "120")):
            raise HTTPException(429, "Too many requests")
        q.append(t)

    def db():
        with Session(engine) as s:
            yield s

    def principal(cred: HTTPAuthorizationCredentials | None = Depends(bearer), s: Session = Depends(db)):
        user_id = cred and auth.resolve_user_id(s, cred.credentials)
        if not user_id:
            raise HTTPException(401, "Invalid or missing token", {"WWW-Authenticate": "Bearer"})
        return user_id, cred.credentials

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc):  # never echo submitted values (passwords)
        return JSONResponse({"detail": [{"field": ".".join(map(str, e["loc"])), "message": e["msg"]}
                                        for e in exc.errors()]}, 422)

    @app.get("/healthz")
    def health(s: Session = Depends(db)):
        s.execute(text("select 1"))
        return {"ok": True}

    @app.post("/api/eval/token", dependencies=[Depends(limit)])
    def eval_token(body: EvalRequest, s: Session = Depends(db)):
        centre = s.get(CityCentroid, body.city)
        if not centre:
            raise HTTPException(503, "Catalog not seeded")
        user = User(id=str(uuid.uuid4()), email=f"eval-{uuid.uuid4()}@eval.invalid", password_hash="!")
        s.add(user)
        s.flush()
        s.add(Profile(user_id=user.id, city=body.city, diet=body.diet, allergens=body.allergens,
                      default_budget=body.budget, latitude=centre.lat, longitude=centre.lng,
                      address_line=f"Evaluation address, central {body.city}"))
        token = auth.issue_token(s, user.id, "eval")
        s.commit()
        return {"token": token}

    @app.post("/api/auth/signup", status_code=201, dependencies=[Depends(limit)])
    def signup(body: Signup, s: Session = Depends(db)):
        user = User(id=str(uuid.uuid4()), email=body.email.strip().lower(),
                    password_hash=auth.hasher.hash(body.password))
        s.add(user)
        try:
            s.flush()
        except IntegrityError:
            raise HTTPException(409, "Email already registered")
        data = body.model_dump(include=set(PROFILE_FIELDS))
        # Old clients that send a full profile are complete; email-only signups are not.
        data["onboarded"] = {"address_line", "city", "diet"} <= body.model_fields_set
        s.add(Profile(user_id=user.id, **data))
        token = auth.issue_token(s, user.id, "user")
        s.commit()
        return {"token": token}

    @app.post("/api/auth/login", dependencies=[Depends(limit)])
    def login(body: Credentials, s: Session = Depends(db)):
        user = s.scalar(select(User).where(User.email == body.email.strip().lower()))
        usable = user is not None and user.password_hash != "!"
        ok = auth.verify_password(user.password_hash if usable else auth.DUMMY_HASH, body.password)
        if not (usable and ok and user.is_active):
            raise HTTPException(401, "Wrong email or password")
        token = auth.issue_token(s, user.id, "user")
        s.commit()
        cart.detach(s, user.id)  # a new sign-in has no chat, so no chat budget
        return {"token": token}

    @app.post("/api/auth/logout", status_code=204)
    def logout(who=Depends(principal), s: Session = Depends(db)):
        s.execute(update(AuthToken).where(AuthToken.token_hash == auth.digest(who[1])).values(revoked_at=now()))
        s.commit()
        cart.detach(s, who[0])

    @app.delete("/api/me", status_code=204, dependencies=[Depends(limit)])
    def delete_account(body: DeleteAccount, who=Depends(principal), s: Session = Depends(db)):
        user = s.get(User, who[0])
        # 403, not 401: a mistyped password must not sign the user out.
        if user.password_hash == "!" or not auth.verify_password(user.password_hash, body.password):
            raise HTTPException(403, "Wrong password. Your account was not deleted.")
        account.erase(s, user.id)

    def view(s, p):
        return {**{f: getattr(p, f) for f in PROFILE_FIELDS}, "email": s.get(User, p.user_id).email}

    @app.get("/api/me")
    def me(who=Depends(principal), s: Session = Depends(db)):
        return view(s, s.get(Profile, who[0]))

    @app.patch("/api/me/profile")
    def patch(body: ProfilePatch, who=Depends(principal), s: Session = Depends(db)):
        p = s.get(Profile, who[0])
        changes = body.model_dump(exclude_unset=True)
        if changes.get("onboarded") is False:
            changes.pop("onboarded")  # completion is one-way
        for k, v in changes.items():
            setattr(p, k, v)
        if changes.get("onboarded") and not p.address_line.strip():
            raise HTTPException(422, "Add a delivery address first")
        s.commit()
        return view(s, p)

    routes.register(app, db, principal)
    ack_link.register(app, engine)
    mcp = mcp_server.attach(app, engine)
    agent.register(app, db, principal, limit, engine, provider or llm.default_provider())
    web = os.getenv("WEB_DIST", "apps/web/dist")
    mimetypes.add_type("application/manifest+json", ".webmanifest")  # missing on older Pythons
    if os.path.isdir(web):  # mounted last, so API and /mcp routes win
        app.mount("/", StaticFiles(directory=web, html=True))
    return app

app = create_app()
