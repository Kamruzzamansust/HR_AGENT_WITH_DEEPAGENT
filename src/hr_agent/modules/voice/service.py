"""Hands the browser a LiveKit token for one voice session. Who the caller is comes from the verified login, never from the request body.

The token only lets the browser join a room of its own and publish its microphone. The voice worker reads the identity (the user id) from the room and
looks the user and role up in the database, so a token cannot raise anyone's permissions.
"""
import uuid
from datetime import timedelta

from livekit import api

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import rbac
from hr_agent.core.config import settings
from hr_agent.core.errors import Unavailable
from hr_agent.modules.audit import service as audit

TTL = timedelta(minutes=10)  # a self-hosted LiveKit server cannot revoke a token, so it stays short


async def start_session(ctx: HRRequestContext) -> dict:
    rbac.authorize(ctx, "voice.use")
    if not (settings.VOICE_ENABLED and settings.LIVEKIT_API_KEY and settings.LIVEKIT_API_SECRET):
        raise Unavailable("Voice is not available right now.")
    room = f"voice-{uuid.uuid4().hex[:12]}"
    token = (api.AccessToken(settings.LIVEKIT_API_KEY, settings.LIVEKIT_API_SECRET)
             .with_identity(ctx.user_id)  # opaque id: LiveKit writes identities to its logs
             .with_ttl(TTL)
             .with_grants(api.VideoGrants(room_join=True, room=room, can_publish=True, can_subscribe=True, can_publish_data=False, can_publish_sources=["microphone"]))
             .with_room_config(api.RoomConfiguration(agents=[api.RoomAgentDispatch(agent_name="hr-voice")]))  # explicit: no worker joins a room it was not sent to
             .to_jwt())
    await audit.record(ctx, "voice.token_issued", target=room)
    return {"url": settings.LIVEKIT_URL, "token": token, "room": room, "expires_in": int(TTL.total_seconds())}
