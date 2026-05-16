"""
Webhook de WhatsApp (Meta Cloud API via 360dialog).

GET  /webhook/wa  → verificación del webhook (Meta lo llama una sola vez)
POST /webhook/wa  → mensajes entrantes de clientes
"""

from fastapi import APIRouter, Request, Query, HTTPException, Depends, BackgroundTasks
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


# ── Verificación del webhook (Meta) ───────────────────────────────────────────

@router.get("/wa")
async def verify_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_challenge: str = Query(alias="hub.challenge"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
):
    """
    Meta llama este endpoint al registrar el webhook.
    Devuelve hub.challenge si el token es correcto.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.meta_verify_token:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Token inválido")


# ── Mensajes entrantes ────────────────────────────────────────────────────────

@router.post("/wa")
async def receive_message(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Recibe el payload de Meta y despacha el procesamiento en background
    para responder a Meta en menos de 5 segundos (requerimiento de la API).
    """
    payload = await request.json()
    logger.debug(f"Webhook recibido: {payload}")

    # Extraer datos del mensaje
    try:
        entry = payload["entry"][0]
        changes = entry["changes"][0]["value"]
        messages = changes.get("messages", [])

        if not messages:
            # Puede ser una notificación de status (leído, entregado) — ignorar
            return {"status": "ok"}

        msg = messages[0]
        wa_id_dest = changes["metadata"]["phone_number_id"]  # número del negocio
        client_phone = msg["from"]
        message_text = msg.get("text", {}).get("body", "")
        message_type = msg["type"]

    except (KeyError, IndexError) as e:
        logger.error(f"Payload inesperado: {e}")
        return {"status": "ok"}  # siempre 200 a Meta

    # Despachar en background para no bloquear
    background_tasks.add_task(
        process_message,
        wa_id_dest=wa_id_dest,
        client_phone=client_phone,
        message_text=message_text,
        message_type=message_type,
    )

    return {"status": "ok"}


async def process_message(
    wa_id_dest: str,
    client_phone: str,
    message_text: str,
    message_type: str,
):
    """
    Lógica principal del agente. Se ejecuta en background.
    En la próxima sesión implementamos:
      1. Tenant resolution
      2. Verificación de suscripción
      3. Carga de contexto Redis
      4. Llamada a Claude
      5. Acción (agendar / responder / pedir info)
    """
    logger.info(
        f"[PENDIENTE] Procesar mensaje | destino={wa_id_dest} "
        f"cliente={client_phone} tipo={message_type} texto='{message_text}'"
    )
    # TODO: implementar en la sesión de BarberAI agent
