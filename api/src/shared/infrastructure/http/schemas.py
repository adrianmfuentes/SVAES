"""Base de los modelos de respuesta HTTP."""
from pydantic import BaseModel, ConfigDict


class ResponseModel(BaseModel):
    # `forbid`: un campo que el modelo no declare falla en vez de perderse en silencio.
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class MessageResponse(ResponseModel):
    message: str


class IdResponse(ResponseModel):
    id: str


class NamedResponse(ResponseModel):
    id: str
    name: str
