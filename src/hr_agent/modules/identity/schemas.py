from pydantic import BaseModel


class DevLogin(BaseModel):
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str


class MeOut(BaseModel):
    user_id: str
    employee_id: int
    role: str
    email: str
