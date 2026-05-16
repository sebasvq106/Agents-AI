"""
Modelos core de la plataforma Agentia.

Tablas:
  tenants               → cada barbería/negocio cliente
  products              → catálogo de productos de la plataforma (BarberAI, EmailAI…)
  bundle_plans          → planes que agrupan varios productos
  tenant_subscriptions  → qué tiene contratado cada tenant
  tenant_services       → servicios que ofrece cada barbería (cortes, tratamientos…)
  tenant_products_stock → productos físicos en venta (plan Pro)
  conversation_context  → estado de cada conversación activa (respaldado en Redis, persistido acá)
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    String, Boolean, Integer, Numeric, Text, DateTime,
    ForeignKey, Enum as SAEnum, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base
import enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class SubscriptionStatus(str, enum.Enum):
    ACTIVE    = "active"
    WARNING   = "warning"    # aviso enviado, faltan ≤5 días
    GRACE     = "grace"      # venció, 3 días de gracia
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


class PlanType(str, enum.Enum):
    BASIC = "basic"
    PRO   = "pro"


class BillingMethod(str, enum.Enum):
    STRIPE = "stripe"
    SINPE  = "sinpe"


# ─── Tenants ──────────────────────────────────────────────────────────────────

class Tenant(Base):
    """Una barbería o negocio registrado en la plataforma."""
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str]              = mapped_column(String(120))
    email: Mapped[str]             = mapped_column(String(255), unique=True)
    phone_owner: Mapped[str]       = mapped_column(String(20))          # tel del dueño
    wa_id: Mapped[str]             = mapped_column(String(20), unique=True)  # número WhatsApp del negocio
    password_hash: Mapped[str]     = mapped_column(String(255))
    is_active: Mapped[bool]        = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]   = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    # Relaciones
    subscription: Mapped["TenantSubscription"]  = relationship(back_populates="tenant", uselist=False)
    services: Mapped[list["TenantService"]]     = relationship(back_populates="tenant", cascade="all, delete-orphan")
    stock: Mapped[list["TenantProductStock"]]   = relationship(back_populates="tenant", cascade="all, delete-orphan")
    conversations: Mapped[list["ConversationContext"]] = relationship(back_populates="tenant", cascade="all, delete-orphan")


# ─── Catálogo de productos de la plataforma ───────────────────────────────────

class Product(Base):
    """Productos de la plataforma: BarberAI, EmailAI, etc."""
    __tablename__ = "products"

    id: Mapped[str]          = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug: Mapped[str]        = mapped_column(String(50), unique=True)   # "barber_ai", "email_ai"
    name: Mapped[str]        = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, default="")
    price_usd: Mapped[float] = mapped_column(Numeric(10, 2))
    is_active: Mapped[bool]  = mapped_column(Boolean, default=True)


class BundlePlan(Base):
    """Planes que agrupan varios productos con precio especial."""
    __tablename__ = "bundle_plans"

    id: Mapped[str]          = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug: Mapped[str]        = mapped_column(String(50), unique=True)
    name: Mapped[str]        = mapped_column(String(100))
    price_usd: Mapped[float] = mapped_column(Numeric(10, 2))
    product_slugs: Mapped[str] = mapped_column(Text)  # JSON: ["barber_ai","email_ai"]
    is_active: Mapped[bool]  = mapped_column(Boolean, default=True)


# ─── Suscripciones ────────────────────────────────────────────────────────────

class TenantSubscription(Base):
    """
    Una sola fila por tenant con todo su estado de suscripción.
    La factura es única y consolida todos los productos activos.
    """
    __tablename__ = "tenant_subscriptions"

    id: Mapped[str]    = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), unique=True)

    plan_type: Mapped[PlanType] = mapped_column(SAEnum(PlanType), default=PlanType.BASIC)
    status: Mapped[SubscriptionStatus] = mapped_column(
        SAEnum(SubscriptionStatus), default=SubscriptionStatus.ACTIVE
    )
    billing_method: Mapped[BillingMethod] = mapped_column(SAEnum(BillingMethod), default=BillingMethod.STRIPE)

    # Fechas clave
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    current_period_end: Mapped[datetime]   = mapped_column(DateTime(timezone=True))
    warning_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    suspended_at: Mapped[datetime | None]    = mapped_column(DateTime(timezone=True), nullable=True)

    # Stripe (si aplica)
    stripe_customer_id: Mapped[str | None]     = mapped_column(String(100), nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # SINPE (si aplica)
    sinpe_confirmed_by: Mapped[str | None] = mapped_column(String(100), nullable=True)  # email del admin
    sinpe_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tenant: Mapped["Tenant"] = relationship(back_populates="subscription")


# ─── Catálogo de la barbería ──────────────────────────────────────────────────

class TenantService(Base):
    """
    Servicios que ofrece la barbería: cortes, tratamientos, etc.
    El agente usa esta tabla para informar precios y duraciones.
    """
    __tablename__ = "tenant_services"

    id: Mapped[str]             = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str]      = mapped_column(ForeignKey("tenants.id"))
    name: Mapped[str]           = mapped_column(String(120))          # "Corte + barba"
    description: Mapped[str]    = mapped_column(Text, default="")
    price_crc: Mapped[int]      = mapped_column(Integer)              # precio en colones
    duration_minutes: Mapped[int] = mapped_column(Integer)           # para bloquear el calendario
    is_active: Mapped[bool]     = mapped_column(Boolean, default=True)
    display_order: Mapped[int]  = mapped_column(Integer, default=0)

    tenant: Mapped["Tenant"] = relationship(back_populates="services")


class TenantProductStock(Base):
    """
    Productos físicos en venta (solo plan Pro).
    El agente puede responder preguntas sobre estos productos.
    """
    __tablename__ = "tenant_products_stock"

    id: Mapped[str]          = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str]   = mapped_column(ForeignKey("tenants.id"))
    name: Mapped[str]        = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    brand: Mapped[str]       = mapped_column(String(100), default="")
    price_crc: Mapped[int]   = mapped_column(Integer)
    stock_qty: Mapped[int]   = mapped_column(Integer, default=0)
    is_active: Mapped[bool]  = mapped_column(Boolean, default=True)

    tenant: Mapped["Tenant"] = relationship(back_populates="stock")

    __table_args__ = (UniqueConstraint("tenant_id", "name"),)


# ─── Contexto conversacional ─────────────────────────────────────────────────

class ConversationContext(Base):
    """
    Estado persistido de cada conversación.
    Redis es la fuente primaria (TTL 30 min); esto es el respaldo.
    """
    __tablename__ = "conversation_contexts"

    id: Mapped[str]          = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str]   = mapped_column(ForeignKey("tenants.id"))
    client_phone: Mapped[str] = mapped_column(String(20))           # número del cliente
    step: Mapped[str]        = mapped_column(String(50), default="start")  # estado del flujo
    context_json: Mapped[str] = mapped_column(Text, default="{}")   # JSON con datos parciales
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    tenant: Mapped["Tenant"] = relationship(back_populates="conversations")

    __table_args__ = (UniqueConstraint("tenant_id", "client_phone"),)
