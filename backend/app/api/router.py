from fastapi import APIRouter

from app.features.auth.api import router as auth_router
from app.features.tasks.api import router as tasks_router
from app.features.tickets.api import router as tickets_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(tickets_router)
router.include_router(tasks_router)


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
