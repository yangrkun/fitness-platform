from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    username: str = Field(..., max_length=50)
    password: str = Field(..., max_length=128)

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

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("不能为空")
        return value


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
