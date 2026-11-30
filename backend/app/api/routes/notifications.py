"""Router notifications."""
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas import NotificationTestResponse, SubscribeInput
from app.services.notifications import NotificationService, get_notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(
    payload: SubscribeInput,
    db: Session = Depends(get_db),
    service: NotificationService = Depends(get_notification_service),
) -> Response:
    if not service.subscribe(db, payload.token):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            "No se pudo suscribir este navegador a los avisos. Intenta de nuevo.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test", response_model=NotificationTestResponse)
def send_test(
    db: Session = Depends(get_db),
    service: NotificationService = Depends(get_notification_service),
) -> NotificationTestResponse:
    return NotificationTestResponse(**service.send_test(db))
