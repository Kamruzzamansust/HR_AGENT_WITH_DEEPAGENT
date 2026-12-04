from pydantic import BaseModel


class Card(BaseModel):
    key: str
    label: str
    value: int
