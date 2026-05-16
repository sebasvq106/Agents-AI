"""
Tareas Celery para el motor de suscripciones.

Flujo:
  active → (5 días antes) warning → (3 días de gracia) → suspended
  suspended → (pago recibido) → active
"""

from datetime import datetime, timezone, timedelta
from celery import shared_task
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.core.models import TenantSubscription, SubscriptionStatus
import logging

logger = logging.getLogger(__name__)


def _get_db() -> Session:
    return SessionLocal()


@shared_task(name="app.core.tasks.subscription_tasks.check_subscriptions")
def check_subscriptions():
    """
    Corre diariamente. Verifica cada suscripción y actualiza su estado.
    """
    db = _get_db()
    try:
        now = datetime.now(timezone.utc)
        subs = db.query(TenantSubscription).filter(
            TenantSubscription.status.in_([
                SubscriptionStatus.ACTIVE,
                SubscriptionStatus.WARNING,
                SubscriptionStatus.GRACE,
            ])
        ).all()

        for sub in subs:
            days_left = (sub.current_period_end - now).days

            if sub.status == SubscriptionStatus.ACTIVE and days_left <= 5:
                sub.status = SubscriptionStatus.WARNING
                sub.warning_sent_at = now
                _notify_warning(sub, days_left)
                logger.info(f"Tenant {sub.tenant_id}: aviso enviado, faltan {days_left} días")

            elif sub.status == SubscriptionStatus.WARNING and days_left <= 0:
                sub.status = SubscriptionStatus.GRACE
                _notify_grace(sub)
                logger.info(f"Tenant {sub.tenant_id}: entró en período de gracia")

            elif sub.status == SubscriptionStatus.GRACE and days_left <= -3:
                sub.status = SubscriptionStatus.SUSPENDED
                sub.suspended_at = now
                _notify_suspended(sub)
                logger.info(f"Tenant {sub.tenant_id}: SUSPENDIDO")

        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Error en check_subscriptions: {e}")
        raise
    finally:
        db.close()


def _notify_warning(sub: TenantSubscription, days_left: int):
    """TODO: enviar WhatsApp al dueño de la barbería."""
    # Se implementa en la siguiente sesión junto con el módulo de notificaciones
    pass


def _notify_grace(sub: TenantSubscription):
    """TODO: enviar WhatsApp urgente al dueño."""
    pass


def _notify_suspended(sub: TenantSubscription):
    """TODO: notificar suspensión."""
    pass


@shared_task(name="app.core.tasks.subscription_tasks.reactivate_subscription")
def reactivate_subscription(tenant_id: str):
    """
    Se llama desde el webhook de Stripe o desde el endpoint de confirmación SINPE.
    Reactiva la suscripción inmediatamente.
    """
    db = _get_db()
    try:
        sub = db.query(TenantSubscription).filter_by(tenant_id=tenant_id).first()
        if not sub:
            logger.error(f"Suscripción no encontrada para tenant {tenant_id}")
            return

        now = datetime.now(timezone.utc)
        sub.status = SubscriptionStatus.ACTIVE
        sub.suspended_at = None
        sub.warning_sent_at = None
        sub.current_period_start = now
        sub.current_period_end = now + timedelta(days=30)

        db.commit()
        logger.info(f"Tenant {tenant_id}: suscripción REACTIVADA")
    except Exception as e:
        db.rollback()
        logger.error(f"Error reactivando suscripción: {e}")
        raise
    finally:
        db.close()
