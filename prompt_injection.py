"""Inject channel/persona-scoped attitudes into the agent prompt."""

import time
from typing import List, Set

from pydantic import ValidationError
from tortoise.exceptions import DoesNotExist, IntegrityError, OperationalError

from nekro_agent.api.core import config as NA_config
from nekro_agent.api.core import logger
from nekro_agent.api.schemas import AgentCtx
from nekro_agent.models.db_chat_channel import DBChatChannel
from nekro_agent.models.db_chat_message import DBChatMessage

from .conf import BasicConfig, plugin
from .data_manager import get_group_attitude, get_user_attitude
from .prompt_renderer import render_group_prompt, render_user_prompt
from .scope import resolve_attitude_scope

store = plugin.store
_config: BasicConfig = plugin.get_config(BasicConfig)

_CN_INSTRUCTION = """
态度管理系统：每次回复前检查是否需要更新态度。
- 用户态度工具：update_user_attitude(user_key, attitude="新态度", relationship="新关系", other="原因")
- 频道态度工具：update_group_attitude(attitude="新氛围", other="原因")
- 工具会自动写入当前聊天频道和当前人设；不要传入其他频道，也不要把当前态度用于其他频道或人设。
- 只有出现持续友善/敌意、明确关系变化或重要事件时才更新用户态度。
- 只有频道整体氛围、规则或性质明显变化时才更新频道态度。
"""

_EN_INSTRUCTION = """
Attitude management: check whether an attitude update is needed before every reply.
- User tool: update_user_attitude(user_key, attitude="new attitude", relationship="new relationship", other="reason")
- Channel tool: update_group_attitude(attitude="new atmosphere", other="reason")
- Scope is automatic: updates apply only to the current chat channel and current persona. Never reuse them in another channel or persona.
- Update a user only for sustained behavior, a clear relationship change, or an important event.
- Update the channel only when its overall atmosphere, rules, or purpose clearly changes.
"""


@plugin.mount_prompt_inject_method(
    name="attitude",
    description="注入当前聊天频道和当前人设的态度信息。",
)
async def attitude(_ctx: AgentCtx) -> str:
    """Build the attitude prompt for exactly one channel/persona scope."""
    instruction = _CN_INSTRUCTION if _config.PromptLanguage == "CN" else _EN_INSTRUCTION
    prompt_parts: List[str] = [instruction]

    try:
        chat_key = _ctx.chat_key
        channel = _ctx.db_chat_channel or await DBChatChannel.get_channel(chat_key=chat_key)
        scope = await resolve_attitude_scope(chat_key, channel)

        history_chat_key = _ctx.from_chat_key or chat_key
        recent_chat_messages: List[DBChatMessage] = await (
            DBChatMessage.filter(
                send_timestamp__gte=max(
                    int(time.time() - NA_config.AI_CHAT_CONTEXT_EXPIRE_SECONDS),
                    int(channel.conversation_start_time.timestamp()),
                ),
                chat_key=history_chat_key,
            )
            .order_by("-send_timestamp")
            .limit(NA_config.AI_CHAT_CONTEXT_MAX_LENGTH)
        )

        user_ids: Set[str] = {
            message.sender_id
            for message in recent_chat_messages
            if message.sender_id != "-1"
        }

        for user_id in user_ids:
            try:
                user_attitude = await get_user_attitude(store, scope, user_id)
                if user_attitude:
                    prompt_parts.append(render_user_prompt(user_attitude))
            except ValidationError as error:
                logger.error(
                    f"用户态度格式错误: user_id={user_id}, chat_key={chat_key}, "
                    f"preset={scope.preset_key}, error={error}"
                )

        try:
            group_attitude = await get_group_attitude(store, scope)
            if group_attitude:
                prompt_parts.append(render_group_prompt(group_attitude))
        except ValidationError as error:
            logger.error(
                f"频道态度格式错误: chat_key={chat_key}, "
                f"preset={scope.preset_key}, error={error}"
            )

        logger.debug(
            f"已加载作用域态度: chat_key={chat_key}, preset={scope.preset_key}, "
            f"users={len(user_ids)}"
        )
        return "\n".join(prompt_parts)
    except (OperationalError, IntegrityError) as error:
        logger.error(f"读取态度数据时数据库错误: chat_key={_ctx.chat_key}, error={error}")
        return instruction
    except DoesNotExist:
        logger.warning(f"态度注入时聊天频道不存在: chat_key={_ctx.chat_key}")
        return instruction
    except Exception as error:
        logger.error(f"态度提示注入失败: chat_key={_ctx.chat_key}, error={error}", exc_info=True)
        return instruction