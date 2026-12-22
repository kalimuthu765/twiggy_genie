import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import create_access_token
from app.database import get_db
from app.models import User, Profile
from app.schemas import EvalTokenRequest, TokenResponse

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post("/token", response_model=TokenResponse)
def eval_token(body: EvalTokenRequest, db: Session = Depends(get_db)):
    """
    Creates a fresh, disposable user with the given profile and returns a
    bearer token usable directly against /mcp. Required by the grading
    contract -- do not change this path or response shape.
    """
    email = f"eval-{uuid.uuid4().hex}@eval.twiggy.local"
    user = User(email=email, password_hash=None)
    db.add(user)
    db.flush()
    profile = Profile(
        user_id=user.id,
        city=body.city,
        diet=body.diet,
        allergens=body.allergens,
        budget=body.budget,
    )
    db.add(profile)
    db.commit()
    return TokenResponse(token=create_access_token(user.id))
