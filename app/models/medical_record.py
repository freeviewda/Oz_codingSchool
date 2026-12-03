from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db.databases import Base

if TYPE_CHECKING:
    from app.models.ai_analysis_result import AIAnalysisResult
    from app.models.patient import Patient
    from app.models.xray_image import XrayImage


class MedicalRecord(Base):
    __tablename__ = "medical_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("patients.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chart_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    symptoms: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, onupdate=func.now())

    patient: Mapped[Patient] = relationship("Patient", back_populates="medical_records")
    ai_analysis_results: Mapped[list[AIAnalysisResult]] = relationship(
        "AIAnalysisResult",
        back_populates="medical_record",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    xray_images: Mapped[list[XrayImage]] = relationship(
        "XrayImage",
        back_populates="medical_record",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
