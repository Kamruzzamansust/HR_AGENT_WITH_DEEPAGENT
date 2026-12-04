from pydantic import BaseModel, Field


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
    employee_code: str | None
    full_name: str | None
    department: str | None
    permissions: list[str]  # what the web app may show; every action is still checked again on the server
    can_use_assistant: bool


class OidcConfig(BaseModel):
    authorization_endpoint: str
    client_id: str
    redirect_uri: str
    scope: str


class AuthConfig(BaseModel):
    dev_login: bool
    oidc: OidcConfig | None = None


class OidcCallback(BaseModel):
    code: str = Field(min_length=1, max_length=2048)
    code_verifier: str = Field(min_length=43, max_length=128)  # RFC 7636
    nonce: str = Field(min_length=16, max_length=128)
