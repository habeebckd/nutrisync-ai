from __future__ import annotations

from app.schemas.common import Confidence, Nutrients, ResponseSchema
from app.schemas.safety import SafetyResultOut


class BarcodeProduct(ResponseSchema):
    barcode: str
    name: str
    brand: str | None
    per_100: Nutrients
    """Per 100 g, or per 100 ml for drinks."""
    confidence: Confidence
    data_source: str
    attribution: str
    safety: SafetyResultOut
