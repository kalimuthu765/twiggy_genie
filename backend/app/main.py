import asyncio
import contextlib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine
from app.routers import auth, restaurants, cart, orders, eval as eval_router
from app.simulator import simulator_loop

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Twiggy Commerce API")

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


@app.get("/health")
def health():
    return {"status": "ok"}


_sim_task = None


@app.on_event("startup")
async def start_simulator():
    global _sim_task
    _sim_task = asyncio.create_task(simulator_loop())


@app.on_event("shutdown")
async def stop_simulator():
    if _sim_task:
        _sim_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await _sim_task
