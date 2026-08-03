import asyncio
import importlib
import logging
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

nekro_agent = types.ModuleType("nekro_agent")
api = types.ModuleType("nekro_agent.api")
core = types.ModuleType("nekro_agent.api.core")
core.logger = logging.getLogger("attitude-test")
models = types.ModuleType("nekro_agent.models")
db_chat_channel = types.ModuleType("nekro_agent.models.db_chat_channel")
db_chat_channel.DBChatChannel = object
sys.modules.update({
    "nekro_agent": nekro_agent,
    "nekro_agent.api": api,
    "nekro_agent.api.core": core,
    "nekro_agent.models": models,
    "nekro_agent.models.db_chat_channel": db_chat_channel,
})

package = types.ModuleType("nekro_plugin_attitude")
package.__path__ = [str(ROOT)]
sys.modules["nekro_plugin_attitude"] = package

scope_module = importlib.import_module("nekro_plugin_attitude.scope")
data_module = importlib.import_module("nekro_plugin_attitude.data_manager")
AttitudeScope = scope_module.AttitudeScope


class MemoryStore:
    def __init__(self):
        self.values = {}

    async def get(self, *, store_key, user_key=None, chat_key=None):
        return self.values.get((store_key, user_key, chat_key))

    async def set(self, *, store_key, value, user_key=None, chat_key=None):
        self.values[(store_key, user_key, chat_key)] = value

    async def delete(self, *, store_key, user_key=None, chat_key=None):
        self.values.pop((store_key, user_key, chat_key), None)


class ScopedStorageTests(unittest.IsolatedAsyncioTestCase):
    async def test_user_attitudes_are_isolated_and_restored(self):
        store = MemoryStore()
        a1 = AttitudeScope("onebot_v11-group_1", "preset:1", "A", "G1")
        a2 = AttitudeScope("onebot_v11-group_1", "preset:2", "B", "G1")
        b1 = AttitudeScope("onebot_v11-group_2", "preset:1", "A", "G2")

        await data_module.update_user_attitude(store, a1, "100", attitude="friendly")
        await data_module.update_user_attitude(store, a2, "100", attitude="cold")
        await data_module.update_user_attitude(store, b1, "100", attitude="neutral")

        self.assertEqual((await data_module.get_user_attitude(store, a1, "100")).attitude, "friendly")
        self.assertEqual((await data_module.get_user_attitude(store, a2, "100")).attitude, "cold")
        self.assertEqual((await data_module.get_user_attitude(store, b1, "100")).attitude, "neutral")
        self.assertEqual(len(store.values), 3)

    async def test_group_attitudes_are_isolated_by_persona_and_channel(self):
        store = MemoryStore()
        scopes = [
            AttitudeScope("onebot_v11-group_1", "preset:1", "A", "G1"),
            AttitudeScope("onebot_v11-group_1", "preset:2", "B", "G1"),
            AttitudeScope("onebot_v11-group_2", "preset:1", "A", "G2"),
        ]
        for scope, value in zip(scopes, ["active", "quiet", "serious"]):
            await data_module.update_group_attitude(store, scope, attitude=value)

        values = [(await data_module.get_group_attitude(store, scope)).attitude for scope in scopes]
        self.assertEqual(values, ["active", "quiet", "serious"])
        self.assertEqual(len(store.values), 3)


if __name__ == "__main__":
    unittest.main()