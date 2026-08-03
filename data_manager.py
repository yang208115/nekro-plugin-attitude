"""Scoped attitude data access."""

from typing import Optional, Tuple

from nekro_agent.api.core import logger

from .model import GroupAttitude, UserAttitude
from .scope import AttitudeScope, scoped_chat_key, scoped_user_key


async def get_user_attitude(store, scope: AttitudeScope, user_id: str) -> Optional[UserAttitude]:
    value = await store.get(
        user_key=scoped_user_key(scope.chat_key, scope.preset_key, user_id),
        store_key="user_info",
    )
    return UserAttitude.model_validate_json(value) if value else None


async def get_group_attitude(store, scope: AttitudeScope) -> Optional[GroupAttitude]:
    value = await store.get(
        chat_key=scoped_chat_key(scope.chat_key, scope.preset_key),
        store_key="group_info",
    )
    return GroupAttitude.model_validate_json(value) if value else None


async def update_user_attitude(
    store,
    scope: AttitudeScope,
    user_id: str,
    username: Optional[str] = None,
    nickname: Optional[str] = None,
    attitude: Optional[str] = None,
    relationship: Optional[str] = None,
    other: Optional[str] = None,
) -> UserAttitude:
    """Update only the record for the specified channel and persona."""
    storage_key = scoped_user_key(scope.chat_key, scope.preset_key, user_id)
    user_attitude = await get_user_attitude(store, scope, user_id)
    if user_attitude is None:
        user_attitude = UserAttitude(
            user_id=user_id,
            username=username or "",
            nickname=nickname or "",
            attitude=attitude or "",
            relationship=relationship or "",
            other=other or "",
            chat_key=scope.chat_key,
            preset_key=scope.preset_key,
            preset_name=scope.preset_name,
        )
    else:
        if username is not None:
            user_attitude.username = username
        if nickname is not None:
            user_attitude.nickname = nickname
        if attitude is not None:
            user_attitude.attitude = attitude
        if relationship is not None:
            user_attitude.relationship = relationship
        if other is not None:
            user_attitude.other = other
        user_attitude.chat_key = scope.chat_key
        user_attitude.preset_key = scope.preset_key
        user_attitude.preset_name = scope.preset_name

    await store.set(
        user_key=storage_key,
        store_key="user_info",
        value=user_attitude.model_dump_json(),
    )
    logger.info(
        f"已更新用户态度: user_id={user_id}, chat_key={scope.chat_key}, "
        f"preset={scope.preset_key}"
    )
    return user_attitude


async def update_group_attitude(
    store,
    scope: AttitudeScope,
    attitude: Optional[str] = None,
    other: Optional[str] = None,
) -> GroupAttitude:
    """Update only the channel attitude for the specified persona."""
    storage_key = scoped_chat_key(scope.chat_key, scope.preset_key)
    group_attitude = await get_group_attitude(store, scope)
    if group_attitude is None:
        group_attitude = GroupAttitude(
            group_id=scope.chat_key,
            channel_name=scope.channel_name,
            attitude=attitude or "",
            other=other or "",
            chat_key=scope.chat_key,
            preset_key=scope.preset_key,
            preset_name=scope.preset_name,
        )
    else:
        if attitude is not None:
            group_attitude.attitude = attitude
        if other is not None:
            group_attitude.other = other
        group_attitude.channel_name = scope.channel_name or group_attitude.channel_name
        group_attitude.chat_key = scope.chat_key
        group_attitude.preset_key = scope.preset_key
        group_attitude.preset_name = scope.preset_name

    await store.set(
        chat_key=storage_key,
        store_key="group_info",
        value=group_attitude.model_dump_json(),
    )
    logger.info(
        f"已更新频道态度: chat_key={scope.chat_key}, preset={scope.preset_key}"
    )
    return group_attitude


async def delete_user_attitude(store, scope: AttitudeScope, user_id: str) -> Tuple[bool, str]:
    storage_key = scoped_user_key(scope.chat_key, scope.preset_key, user_id)
    if not await store.get(user_key=storage_key, store_key="user_info"):
        return False, f"当前频道和人设下不存在用户 {user_id} 的态度"
    await store.delete(user_key=storage_key, store_key="user_info")
    return True, f"已删除用户 {user_id} 在当前频道和人设下的态度"


async def delete_group_attitude(store, scope: AttitudeScope) -> Tuple[bool, str]:
    storage_key = scoped_chat_key(scope.chat_key, scope.preset_key)
    if not await store.get(chat_key=storage_key, store_key="group_info"):
        return False, "当前频道和人设下不存在频道态度"
    await store.delete(chat_key=storage_key, store_key="group_info")
    return True, "已删除当前频道和人设下的频道态度"