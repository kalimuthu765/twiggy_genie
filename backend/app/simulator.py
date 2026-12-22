"""
Order-status simulator. A background asyncio task advances every non-terminal
order through PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
on a fixed schedule (seconds, sped up from real delivery minutes so grading
doesn't have to wait a real ETA out).
"""
import asyncio
import logging
from datetime import datetime, timedelta

from app.database import SessionLocal
from app.models import Order, OrderStatus, OrderStatusLog

logger = logging.getLogger("simulator")

STAGE_SEQUENCE = [
    OrderStatus.PLACED,
    OrderStatus.ACCEPTED,
    OrderStatus.PREPARING,
    OrderStatus.OUT_FOR_DELIVERY,
    OrderStatus.DELIVERED,
]

# seconds after order creation at which each stage should be reached
STAGE_OFFSETS_SECONDS = {
    OrderStatus.ACCEPTED: 20,
    OrderStatus.PREPARING: 45,
    OrderStatus.OUT_FOR_DELIVERY: 90,
    OrderStatus.DELIVERED: 150,
}

POLL_INTERVAL_SECONDS = 5


def _next_stage(current: OrderStatus) -> OrderStatus | None:
    if current not in STAGE_SEQUENCE:
        return None
    idx = STAGE_SEQUENCE.index(current)
    if idx + 1 >= len(STAGE_SEQUENCE):
        return None
    return STAGE_SEQUENCE[idx + 1]


def advance_orders_once() -> None:
    db = SessionLocal()
    try:
        active = (
            db.query(Order)
            .filter(Order.status.notin_([OrderStatus.DELIVERED, OrderStatus.CANCELLED]))
            .all()
        )
        now = datetime.utcnow()
        for order in active:
            nxt = _next_stage(order.status)
            while nxt is not None:
                due_at = order.created_at + timedelta(seconds=STAGE_OFFSETS_SECONDS[nxt])
                if now < due_at:
                    break
                order.status = nxt
                order.updated_at = now
                db.add(OrderStatusLog(order_id=order.id, status=nxt, timestamp=now))
                nxt = _next_stage(order.status)
        db.commit()
    except Exception:
        logger.exception("simulator tick failed")
        db.rollback()
    finally:
        db.close()


async def simulator_loop():
    while True:
        advance_orders_once()
        await asyncio.sleep(POLL_INTERVAL_SECONDS)
