from uuid import UUID

from fastapi import APIRouter

from app.api.dependencies import CurrentPrincipal
from app.core.errors import not_implemented

router = APIRouter(tags=["challenges"])


@router.get("/challenges")
async def list_challenges(_: CurrentPrincipal):
    raise not_implemented("Challenge listing")


@router.get("/challenges/{challenge_id}")
async def get_challenge(_: CurrentPrincipal, challenge_id: UUID):
    raise not_implemented("Challenge detail")


@router.get("/challenges/{challenge_id}/leaderboard")
async def get_challenge_leaderboard(_: CurrentPrincipal, challenge_id: UUID):
    raise not_implemented("Challenge leaderboard")


@router.get("/societies/{society_id}/leaderboard")
async def get_society_leaderboard(_: CurrentPrincipal, society_id: UUID):
    raise not_implemented("Society leaderboard")


@router.get("/profiles/me/challenges")
async def get_my_challenges(_: CurrentPrincipal):
    raise not_implemented("Profile challenge progress")

