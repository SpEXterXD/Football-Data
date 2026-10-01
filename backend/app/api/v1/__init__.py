"""API v1 router aggregation.

`compare` is registered before `teams`/`players` so `/teams/compare` and
`/players/compare` are matched before the `/{id}` routes.
"""

from fastapi import APIRouter

from app.api.v1 import (
    compare,
    dashboard,
    fixtures,
    health,
    leagues,
    players,
    search,
    teams,
)

api_router = APIRouter(prefix="/api/v1")
for module in (health, dashboard, leagues, compare, teams, players, fixtures, search):
    api_router.include_router(module.router)
