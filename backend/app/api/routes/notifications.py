"""Router notifications."""
from fastapi import APIRouter, Depends, Response, status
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
    service.subscribe(db, payload.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/test", response_model=NotificationTestResponse)
def send_test(
    db: Session = Depends(get_db),
    service: NotificationService = Depends(get_notification_service),
) -> NotificationTestResponse:
    return NotificationTestResponse(**service.send_test(db))
