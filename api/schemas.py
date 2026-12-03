from pydantic import BaseModel, Field

class PredictionInput(BaseModel):
    price: float = Field(ge=0)
    quantity: int = Field(ge=1)
    category: str
    customer_segment: str
    channel: str
    device_type: str
    order_dayofweek: int = Field(ge=0, le=6)
    order_month: int = Field(ge=1, le=12)

    class Config:
        schema_extra = {
            "example": {
                "price": 29.99, "quantity": 2, "category": "Electronics",
                "customer_segment": "Regular", "channel": "Direct",
                "device_type": "Mobile", "order_dayofweek": 1, "order_month": 11
            }
        }
