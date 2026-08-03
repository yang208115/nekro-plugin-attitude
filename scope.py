"""Helpers for isolating attitude records by chat channel and persona."""

from dataclasses import dataclass
from hashlib import sha256
from typing import Optional

from nekro_agent.models.db_chat_channel import DBChatChannel


@dataclass(frozen=True)
class AttitudeScope:
    chat_key: str
    preset_key: str
    preset_name: str
    channel_name: str


def scoped_chat_key(chat_key: str, preset_key: str) -> str:
    """Return a stable key that fits DBPluginData.target_chat_key (64 chars)."""
    value = f"{chat_key}|{preset_key}"
    return f"att:{sha256(value.encode('utf-8')).hexdigest()[:40]}"


def scoped_user_key(chat_key: str, preset_key: str, user_id: str) -> str:
    """Return the user attitude key for one channel/persona/user tuple."""
    value = f"{chat_key}|{preset_key}|{user_id}"
    return f"att:{sha256(value.encode('utf-8')).hexdigest()}"


async def resolve_attitude_scope(
    chat_key: str,
    channel: Optional[DBChatChannel] = None,
) -> AttitudeScope:
    """Resolve the channel's effective preset, including the system default."""
    channel = channel or await DBChatChannel.get_channel(chat_key=chat_key)
    preset = await channel.get_preset()
    preset_id = getattr(preset, "id", None)
    preset_key = f"preset:{preset_id}" if preset_id is not None else "preset:default"
    preset_name = str(
        getattr(preset, "name", None)
        or getattr(preset, "title", None)
        or "Default"
    )
    return AttitudeScope(
        chat_key=chat_key,
        preset_key=preset_key,
        preset_name=preset_name,
        channel_name=str(getattr(channel, "channel_name", "") or ""),
    )