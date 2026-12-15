"""Request/response models. Chat models are added in Step 6."""
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    tables_loaded: int