from pydantic import BaseModel


class ImportOut(BaseModel):
    rows: int
    created: int
    updated: int
