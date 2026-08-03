"""Web UI and record-based attitude management API."""

import os
from typing import List, Optional, Type, TypeVar

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from nekro_agent.models.db_plugin_data import DBPluginData

from .conf import plugin
from .model import GroupAttitude, UserAttitude

router = APIRouter()
ModelT = TypeVar("ModelT", UserAttitude, GroupAttitude)


class UserAttitudeUpdate(BaseModel):
    username: Optional[str] = None
    nickname: Optional[str] = None
    attitude: Optional[str] = None
    relationship: Optional[str] = None
    other: Optional[str] = None


class GroupAttitudeUpdate(BaseModel):
    attitude: Optional[str] = None
    other: Optional[str] = None


class DeleteResponse(BaseModel):
    success: bool
    message: str


def _web_file(filename: str, media_type: str) -> FileResponse:
    return FileResponse(os.path.join(os.path.dirname(__file__), "web", filename), media_type=media_type)


def _parse_record(data: DBPluginData, model_type: Type[ModelT]) -> ModelT:
    model = model_type.model_validate_json(data.data_value)
    model.record_id = data.id
    return model


async def _get_record(record_id: int, data_key: str) -> DBPluginData:
    record = await DBPluginData.get_or_none(
        id=record_id,
        plugin_key=plugin.key,
        data_key=data_key,
    )
    if record is None:
        raise HTTPException(status_code=404, detail=f"态度记录 {record_id} 不存在")
    return record


@router.get("/")
async def webui_index():
    return _web_file("index.html", "text/html")


@router.get("/style.css")
async def webui_style():
    return _web_file("style.css", "text/css")


@router.get("/script.js")
async def webui_script():
    return _web_file("script.js", "text/javascript")


@router.get("/users", response_model=List[UserAttitude])
async def get_all_users():
    try:
        rows = await DBPluginData.filter(plugin_key=plugin.key, data_key="user_info").all()
        return [_parse_record(row, UserAttitude) for row in rows if row.data_value]
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"获取用户态度列表失败: {error}") from error


@router.put("/users/records/{record_id}", response_model=UserAttitude)
async def update_user_record(record_id: int, update: UserAttitudeUpdate):
    record = await _get_record(record_id, "user_info")
    attitude = _parse_record(record, UserAttitude)
    for field, value in update.model_dump(exclude_none=True).items():
        setattr(attitude, field, value)
    attitude.record_id = 0
    record.data_value = attitude.model_dump_json(exclude={"record_id"})
    await record.save(update_fields=["data_value"])
    attitude.record_id = record.id
    return attitude


@router.delete("/users/records/{record_id}", response_model=DeleteResponse)
async def delete_user_record(record_id: int):
    record = await _get_record(record_id, "user_info")
    await record.delete()
    return DeleteResponse(success=True, message=f"已删除用户态度记录 {record_id}")


@router.get("/groups", response_model=List[GroupAttitude])
async def get_all_groups():
    try:
        rows = await DBPluginData.filter(plugin_key=plugin.key, data_key="group_info").all()
        return [_parse_record(row, GroupAttitude) for row in rows if row.data_value]
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"获取频道态度列表失败: {error}") from error


@router.put("/groups/records/{record_id}", response_model=GroupAttitude)
async def update_group_record(record_id: int, update: GroupAttitudeUpdate):
    record = await _get_record(record_id, "group_info")
    attitude = _parse_record(record, GroupAttitude)
    for field, value in update.model_dump(exclude_none=True).items():
        setattr(attitude, field, value)
    attitude.record_id = 0
    record.data_value = attitude.model_dump_json(exclude={"record_id"})
    await record.save(update_fields=["data_value"])
    attitude.record_id = record.id
    return attitude


@router.delete("/groups/records/{record_id}", response_model=DeleteResponse)
async def delete_group_record(record_id: int):
    record = await _get_record(record_id, "group_info")
    await record.delete()
    return DeleteResponse(success=True, message=f"已删除频道态度记录 {record_id}")