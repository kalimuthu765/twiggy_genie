import asyncio
import contextlib
from urllib.parse import urlparse

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.transport_security import TransportSecuritySettings

from app.config import settings
from app.database import Base, engine
from app.mcp_server import mcp_server
from app.routers import auth, restaurants, cart, orders, eval as eval_router, chat
from app.simulator import simulator_loop

Base.metadata.create_all(bind=engine)

# streamable_http_app() only auto-enables DNS-rebinding Host-header checks
# for host in {127.0.0.1, localhost, ::1} (its default `host` param), so a
# deployed server's real hostname would otherwise be silently rejected with
# "Invalid Host header". Configure it explicitly instead, so the real public
# host is both known and actually checked (never skip the protection outright).
_issuer_host = urlparse(settings.mcp_issuer_url).hostname or "localhost"
_transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=[_issuer_host, "localhost", "127.0.0.1"],
    allowed_origins=[settings.mcp_issuer_url, "http://localhost:5173"],
)

mcp_asgi_app = mcp_server.streamable_http_app(
    streamable_http_path="/mcp", transport_security=_transport_security,
)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    sim_task = asyncio.create_task(simulator_loop())
    # The MCP sub-app's own lifespan starts its StreamableHTTPSessionManager;
    # mounting it with app.mount() does not forward lifespan events on its
    # own, so we enter it explicitly here.
    async with mcp_asgi_app.router.lifespan_context(mcp_asgi_app):
        try:
            yield
        finally:
            sim_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sim_task


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(eval_router.router)
app.include_router(chat.router)


@app.get("/health")
def health():
    return {"status": "ok"}


# Mounted last: Starlette matches routes in registration order, and a Mount
# at "/" matches every path as a prefix, so every route above must be
# registered before this or it gets shadowed. The MCP app's own internal
# route is exactly "/mcp".
app.mount("/", mcp_asgi_app)
