"""People who help in the shop. Only the admin can see or change them."""
from fastapi import APIRouter, Depends, HTTPException

from app.database import database
from app.schemas import TeamIn, TeamNameIn
from app.security import require_owner

router = APIRouter(prefix="/api/team", tags=["Team"], dependencies=[Depends(require_owner)])


@router.get("")
def get_team():
    with database() as db:
        rows = db.execute(
            "SELECT id, name, email, role FROM users WHERE role != 'customer' ORDER BY name"
        ).fetchall()
    return {"team": [dict(r) for r in rows]}


@router.put("")
def set_role(body: TeamIn):
    """The person makes a normal account first, so only they know the password."""
    with database() as db:
        cur = db.execute(
            "UPDATE users SET role = ? WHERE email = ?", (body.role, body.email.strip().lower())
        )
    if cur.rowcount == 0:
        raise HTTPException(
            404, "No account with this email. Ask them to create an account in the shop first"
        )
    return {"ok": True}


@router.put("/{user_id}/name")
def set_name(user_id: int, body: TeamNameIn):
    with database() as db:
        cur = db.execute(
            "UPDATE users SET name = ? WHERE id = ? AND role != 'customer'", (body.name, user_id)
        )
    if cur.rowcount == 0:
        raise HTTPException(404, "This person is not in the team any more")
    return {"ok": True}