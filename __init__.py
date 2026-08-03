from fastapi import APIRouter

from nekro_agent.core.logger import logger

from .conf import BasicConfig, plugin
from .handlers import *

__all__ = ["plugin"]

config: BasicConfig = plugin.get_config(BasicConfig)


@plugin.mount_init_method()
async def initialize_plugin():
    """Initialize without recreating legacy global attitude records."""
    logger.info("Attitude 插件已启用频道 + 人设隔离存储；旧全局记录保留但不再自动加载。")


@plugin.mount_router()
def create_router() -> APIRouter:
    if not config.WebUi:
        return APIRouter()
    from .router import router
    return router