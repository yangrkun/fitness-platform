from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .utils import fmt_dt


class RegisterRequest(BaseModel):
    username: str = Field(..., max_length=50)
    password: str = Field(..., max_length=128)
    captcha_id: str | None = Field(default=None, max_length=64)
    captcha_code: str | None = Field(default=None, max_length=10)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not 2 <= len(value) <= 50:
            raise ValueError("长度需为 2-50 个字符")
        if any(ch.isspace() for ch in value):
            raise ValueError("不能包含空格")
        return value

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not 6 <= len(value) <= 128:
            raise ValueError("长度需为 6-128 个字符")
        return value


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)
    captcha_id: str | None = Field(default=None, max_length=64)
    captcha_code: str | None = Field(default=None, max_length=10)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value


class UsernameUpdateRequest(BaseModel):
    """改 ID：10 位纯数字，可反复改，不能和别人重复。"""

    username: str = Field(..., max_length=20)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if len(value) != 10 or not value.isdigit():
            raise ValueError("ID 必须是 10 位数字")
        return value


class PhoneRequest(BaseModel):
    phone: str = Field(default="", max_length=20)


class CodeLoginRequest(BaseModel):
    phone: str = Field(default="", max_length=20)
    code: str = Field(default="", max_length=6)


class ProjectPayload(BaseModel):
    project_name: str = Field(..., max_length=100)
    goal: str = Field(..., max_length=100)
    height: float = Field(..., ge=50, le=260)
    weight: float = Field(..., ge=20, le=300)
    age: int = Field(..., ge=10, le=120)
    gender: str = Field(..., max_length=10)
    fit_level: str = Field(..., max_length=50)
    injury: str = Field(default="", max_length=1000)
    equipment: str = Field(default="", max_length=1000)
    week_train_days: int = Field(..., ge=1, le=7)
    diet_taboo: str = Field(default="", max_length=1000)

    @field_validator("project_name", "goal", "gender", "fit_level")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("injury", "equipment", "diet_taboo")
    @classmethod
    def strip_optional_text(cls, value: str) -> str:
        return value.strip()


class ProjectUpdateRequest(ProjectPayload):
    pass


class ChatSendRequest(BaseModel):
    project_id: int = Field(..., gt=0)
    user_message: str = Field(..., max_length=4000)
    stream: bool = False

    @field_validator("user_message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value


class PlanGenerateRequest(BaseModel):
    project_id: int = Field(..., gt=0)
    week_start: date | None = None
    force: bool = False


class CheckinRequest(BaseModel):
    item_id: int = Field(..., gt=0)


class PlanMarketCard(BaseModel):
    """方案市场卡片。price 用 float 返回，避免 Decimal 序列化问题。"""

    id: int
    title: str
    summary: str
    price: float
    author_id: int
    author_nickname: str
    author_avatar: str
    exercise_count: int
    copied_count: int


class PlanMarketItem(BaseModel):
    exercise: str
    sets: int
    reps: str
    rest_seconds: int


class PlanMarketDay(BaseModel):
    day_index: int
    day_label: str
    focus: str
    is_rest: bool
    items: list[PlanMarketItem]


class PlanMarketDetail(BaseModel):
    """方案市场详情：7 天只读清单，不带打卡状态与作者隐私字段。"""

    id: int
    title: str
    summary: str
    price: float
    week_start: date
    author_id: int
    author_nickname: str
    author_avatar: str
    is_mine: bool
    days: list[PlanMarketDay]


class PlanPublishRequest(BaseModel):
    """发布/下架请求。具体校验放在 service，保证错误文案是 400 而不是 422。"""

    title: str = ""
    summary: str = ""
    price: float = 0
    is_public: bool = True


class PlanCopyRequest(BaseModel):
    project_id: int = Field(..., gt=0)


class MessageSendRequest(BaseModel):
    to_user_id: int = Field(..., gt=0)
    content: str = Field(default="")


class UserDisableRequest(BaseModel):
    disabled: bool


class BookingCreateRequest(BaseModel):
    """预约请求。场馆信息由前端从高德带来，后端原样冗余保存。"""

    place_id: str = Field(..., max_length=64)
    place_name: str = Field(..., max_length=100)
    place_address: str = Field(default="", max_length=255)
    place_lng: float | None = Field(default=None, ge=-180, le=180)
    place_lat: float | None = Field(default=None, ge=-90, le=90)
    booking_time: datetime
    remark: str = Field(default="", max_length=100)

    @field_validator("place_id", "place_name")
    @classmethod
    def strip_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value

    @field_validator("place_address", "remark")
    @classmethod
    def strip_optional(cls, value: str) -> str:
        return value.strip()


class PlanMineCard(BaseModel):
    """「我的方案」列表项：跨项目汇总，前端直接渲染与发布。"""

    plan_id: int
    project_id: int
    project_name: str
    week_start: date
    is_public: bool
    title: str
    price: float
    exercise_count: int
    day_count: int


class ProfileUpdateRequest(BaseModel):
    nickname: str = Field(..., max_length=50)
    bio: str = Field(default="", max_length=200)
    avatar: str = Field(default="", max_length=255)

    @field_validator("nickname")
    @classmethod
    def validate_nickname(cls, value: str) -> str:
        value = value.strip()
        if not 1 <= len(value) <= 20:
            raise ValueError("长度需为 1-20 个字符")
        return value

    @field_validator("bio", "avatar")
    @classmethod
    def strip_optional(cls, value: str) -> str:
        return value.strip()


class PostCreateRequest(BaseModel):
    content: str = Field(default="", max_length=2000)
    images: list[str] = Field(default_factory=list, max_length=9)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        return value.strip()

    @field_validator("images")
    @classmethod
    def validate_images(cls, value: list[str]) -> list[str]:
        cleaned = []
        for url in value:
            url = (url or "").strip()
            if not url:
                continue
            if len(url) > 255:
                raise ValueError("图片地址过长")
            if not (url.startswith("/api/uploads/") or url.startswith("/demo/")):
                raise ValueError("图片地址不合法，请重新上传")
            cleaned.append(url)
        if len(cleaned) > 9:
            raise ValueError("最多上传 9 张图片")
        return cleaned

    @model_validator(mode="after")
    def validate_non_empty(self):
        if not self.content and not self.images:
            raise ValueError("文字和图片至少填一项")
        return self


class CommentCreateRequest(BaseModel):
    post_id: int = Field(..., gt=0)
    content: str = Field(..., max_length=300)
    parent_id: int = Field(0, ge=0, description="回复的根评论 id，0 表示直接评论动态")

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value


class LikeRequest(BaseModel):
    post_id: int = Field(..., gt=0)


class Progress(BaseModel):
    completed: int = Field(..., ge=0)
    total: int = Field(..., ge=0)
    rate: float = Field(..., ge=0, le=1)


class PlanItemPayload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    exercise: str
    sets: int
    reps: str
    rest_seconds: int
    note: str

    @field_validator("exercise")
    @classmethod
    def validate_exercise(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("动作名称不能为空")
        if len(value) > 60:
            raise ValueError("exercise 不能超过 60 个字符")
        return value

    @field_validator("sets")
    @classmethod
    def validate_sets(cls, value: int) -> int:
        if not 1 <= value <= 10:
            raise ValueError("sets 必须在 1-10 之间")
        return value

    @field_validator("reps")
    @classmethod
    def validate_reps(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reps 不能为空")
        if len(value) > 20:
            raise ValueError("reps 不能超过 20 个字符")
        return value

    @field_validator("rest_seconds")
    @classmethod
    def validate_rest_seconds(cls, value: int) -> int:
        if not 0 <= value <= 300:
            raise ValueError("rest_seconds 必须在 0-300 之间")
        return value

    @field_validator("note")
    @classmethod
    def validate_note(cls, value: str) -> str:
        if len(value) > 255:
            raise ValueError("note 不能超过 255 个字符")
        return value


class PlanDayPayload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    day_index: int = Field(..., ge=0, le=6)
    day_label: str
    focus: str
    is_rest: bool
    items: list[PlanItemPayload]

    @field_validator("day_label")
    @classmethod
    def validate_day_label(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("day_label 不能为空")
        if len(value) > 10:
            raise ValueError("day_label 不能超过 10 个字符")
        return value

    @field_validator("focus")
    @classmethod
    def validate_focus(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("focus 不能为空")
        if len(value) > 60:
            raise ValueError("focus 不能超过 60 个字符")
        return value

    @model_validator(mode="after")
    def validate_items(self):
        if self.is_rest and self.items:
            raise ValueError("休息日 items 必须为空数组")
        if not self.is_rest and not 3 <= len(self.items) <= 6:
            raise ValueError(
                f"训练日 {self.day_label} 需要 3-6 个动作，当前 {len(self.items)} 个"
            )
        return self


class PlanPayload(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True)

    days: list[PlanDayPayload]

    @model_validator(mode="after")
    def validate_days(self):
        if len(self.days) != 7:
            raise ValueError(f"days 必须恰好 7 个，当前 {len(self.days)} 个")
        indexes = [day.day_index for day in self.days]
        if sorted(indexes) != list(range(7)):
            raise ValueError("day_index 必须覆盖 0-6 且不重复")
        return self


def build_plan_response(
    plan: Any,
    progress: Progress | dict | None = None,
    completed_item_ids: set[int] | None = None,
) -> dict[str, Any]:
    """把 ORM 计划对象组装成接口返回结构，注入完成状态与进度。"""

    if isinstance(progress, Progress):
        progress_data = progress.model_dump()
    elif progress is None:
        progress_data = {"completed": 0, "total": 0, "rate": 0.0}
    else:
        progress_data = dict(progress)
    completed_ids = set(completed_item_ids or ())

    days = sorted(plan.days, key=lambda day: day.day_index)
    return {
        "plan_id": plan.id,
        "week_start": plan.week_start.isoformat(),
        "week_label": plan.week_label,
        "goal_snapshot": plan.goal_snapshot,
        "created_at": fmt_dt(plan.created_at),
        "progress": progress_data,
        "days": [
            {
                "day_index": day.day_index,
                "day_label": day.day_label,
                "focus": day.focus,
                "is_rest": day.is_rest,
                "items": [
                    {
                        "id": item.id,
                        "exercise": item.exercise,
                        "sets": item.sets,
                        "reps": item.reps,
                        "rest_seconds": item.rest_seconds,
                        "note": item.note,
                        "completed": item.id in completed_ids,
                    }
                    for item in sorted(day.items, key=lambda row: row.sort_order)
                ],
            }
            for day in days
        ],
    }
