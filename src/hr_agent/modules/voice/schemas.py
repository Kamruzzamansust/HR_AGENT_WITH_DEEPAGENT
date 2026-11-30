from pydantic import BaseModel


class VoiceToken(BaseModel):
    url: str  # LiveKit server the browser connects to
    token: str  # short-lived; identity is the user id, never a name or email
    room: str
    expires_in: int  # seconds
