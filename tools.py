"""Sandbox tools and chat commands for scoped attitude records."""

from typing import Optional

from nonebot import on_command
from nonebot.adapters import Bot, Message
from nonebot.adapters.onebot.v11 import MessageEvent
from nonebot.matcher import Matcher
from nonebot.params import CommandArg
from pydantic import ValidationError
from tortoise.exceptions import IntegrityError, OperationalError

from nekro_agent.adapters.onebot_v11.tools.onebot_util import get_chat_info_old
from nekro_agent.api.core import logger
from nekro_agent.api.plugin import SandboxMethodType
from nekro_agent.api.schemas import AgentCtx

from .conf import plugin
from .data_manager import (
    get_group_attitude,
    get_user_attitude,
    update_group_attitude,
    update_user_attitude,
)
from .decorators import retry_on_failure
from .scope import resolve_attitude_scope

store = plugin.store


def _handle_attitude_update_exception(error: Exception, entity_type: str, entity_key: str):
    if isinstance(error, ValueError):
        logger.error(f"{entity_type}态度更新参数验证失败: {entity_key}, error={error}")
        raise error
    if isinstance(error, ValidationError):
        logger.error(f"{entity_type}态度数据模型验证失败: {entity_key}, error={error}")
        raise ValueError(f"数据格式错误: {error}") from error
    if isinstance(error, (OperationalError, IntegrityError)):
        logger.error(f"{entity_type}态度数据库操作失败: {entity_key}, error={error}")
        raise error
    logger.error(f"{entity_type}态度更新发生未知错误: {entity_key}, error={error}", exc_info=True)
    raise RuntimeError(f"更新{entity_type}态度时发生未知错误: {error}") from error


@plugin.mount_sandbox_method(
    method_type=SandboxMethodType.TOOL,
    name="update_user_attitude",
    description="更新当前聊天频道、当前人设下指定用户的态度，不影响其他频道或人设。",
)
@retry_on_failure(max_retries=3, delay=1.0)
async def update_user_attitude_tool(
    _ctx: AgentCtx,
    user_key: str,
    attitude: Optional[str] = None,
    relationship: Optional[str] = None,
    other: Optional[str] = None,
) -> None:
    """Update one user's attitude in the current channel/persona scope."""
    try:
        scope = await resolve_attitude_scope(_ctx.chat_key, _ctx.db_chat_channel)
        await update_user_attitude(
            store,
            scope,
            user_key,
            attitude=attitude,
            relationship=relationship,
            other=other,
        )
    except Exception as error:
        _handle_attitude_update_exception(error, "用户", user_key)


@plugin.mount_sandbox_method(
    method_type=SandboxMethodType.TOOL,
    name="update_group_attitude",
    description="更新当前聊天频道、当前人设的整体态度，不影响其他频道或人设。",
)
@retry_on_failure(max_retries=3, delay=1.0)
async def update_group_attitude_tool(
    _ctx: AgentCtx,
    attitude: Optional[str] = None,
    other: Optional[str] = None,
) -> None:
    """Update the current channel's attitude for the current persona."""
    try:
        scope = await resolve_attitude_scope(_ctx.chat_key, _ctx.db_chat_channel)
        await update_group_attitude(store, scope, attitude=attitude, other=other)
    except Exception as error:
        _handle_attitude_update_exception(error, "频道", _ctx.chat_key)


@on_command("query_attitude").handle()
async def query_attitude(
    matcher: Matcher,
    event: MessageEvent,
    bot: Bot,
    arg: Message = CommandArg(),
):
    """Query attitudes in the command's current channel/persona scope."""
    del bot
    user_id = arg.extract_plain_text().strip()
    chat_key, _ = await get_chat_info_old(event=event)
    scope = await resolve_attitude_scope(chat_key)

    if not user_id:
        group_attitude = await get_group_attitude(store, scope)
        if not group_attitude:
            await matcher.finish("当前频道和当前人设尚未记录频道态度。")
        await matcher.finish(
            f"频道【{group_attitude.channel_name or scope.chat_key}】\n"
            f"人设：{scope.preset_name}\n"
            f"态度：{group_attitude.attitude or '未设置'}\n"
            f"其他：{group_attitude.other or '无'}"
        )

    user_attitude = await get_user_attitude(store, scope, user_id)
    if not user_attitude:
        await matcher.finish(f"当前频道和当前人设尚未记录用户【{user_id}】的态度。")
    await matcher.finish(
        f"用户【{user_attitude.username or user_attitude.user_id}】\n"
        f"人设：{scope.preset_name}\n"
        f"称呼：{user_attitude.nickname or '未设置'}\n"
        f"态度：{user_attitude.attitude or '未设置'}\n"
        f"关系：{user_attitude.relationship or '未设置'}\n"
        f"其他：{user_attitude.other or '无'}"
    )