from typing import Optional

from pydantic import BaseModel, Field


class PredictionInput(BaseModel):
    """Features available at order placement; order_id must be pseudonymous."""

    order_id: Optional[str] = Field(
        default=None, min_length=1, max_length=128,
        description="Optional pseudonymous order key for linking a later dispatch outcome; never send customer personal data.",
    )
    price: float = Field(ge=0, allow_inf_nan=False, description="Unit price")
    quantity: int = Field(ge=1)
    category: str = Field(min_length=1, max_length=80)
    customer_segment: str = Field(min_length=1, max_length=80)
    channel: str = Field(min_length=1, max_length=80)
    device_type: str = Field(min_length=1, max_length=80)
    order_dayofweek: int = Field(ge=0, le=6, description="Monday=0, Sunday=6")
    order_month: int = Field(ge=1, le=12)

    class Config:
        extra = "forbid"
        anystr_strip_whitespace = True
        schema_extra = {
            "example": {
                "price": 29.99,
                "quantity": 2,
                "category": "Electronics",
                "customer_segment": "Returning",
                "channel": "Organic",
                "device_type": "Mobile",
                "order_dayofweek": 1,
                "order_month": 11,
            }
        }


class PredictionOutput(BaseModel):
    dispatch_over_5_days: int = Field(ge=0, le=1)
    dispatch_over_5_days_probability: float = Field(ge=0, le=1)
    prediction_label: str
