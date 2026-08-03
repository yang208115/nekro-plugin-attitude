from pydantic import BaseModel, Field


class UserAttitude(BaseModel):
    """用户在指定聊天频道和人设下的态度。"""

    id: int = Field(default=0, description="Nekro 用户记录 ID")
    record_id: int = Field(default=0, description="插件数据记录 ID")
    user_id: str = Field(..., description="用户 ID")
    username: str = Field(default="", description="用户名")
    nickname: str = Field(default="", description="称呼")
    attitude: str = Field(default="", description="用户态度")
    relationship: str = Field(default="", description="关系")
    other: str = Field(default="", description="其他，会注入提示词")
    chat_key: str = Field(default="", description="所属聊天频道")
    preset_key: str = Field(default="", description="所属人设标识")
    preset_name: str = Field(default="", description="所属人设名称")


class GroupAttitude(BaseModel):
    """聊天频道在指定人设下的整体态度。"""

    id: int = Field(default=0, description="Nekro 频道记录 ID")
    record_id: int = Field(default=0, description="插件数据记录 ID")
    group_id: str = Field(..., description="频道 ID")
    channel_name: str = Field(default="", description="聊天频道名称")
    attitude: str = Field(default="", description="频道态度")
    other: str = Field(default="", description="其他，会注入提示词")
    chat_key: str = Field(default="", description="完整聊天频道标识")
    preset_key: str = Field(default="", description="所属人设标识")
    preset_name: str = Field(default="", description="所属人设名称")