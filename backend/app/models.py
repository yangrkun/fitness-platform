from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# MySQL 使用 BIGINT；SQLite（集成测试 / 本地快速验证）需要 INTEGER 才能自增。
ID_TYPE = BigInteger().with_variant(Integer, "sqlite")
DAY_INDEX_TYPE = SmallInteger().with_variant(TINYINT, "mysql")


class User(Base):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    # 真手机号，验证码登录按它找账号；老账号没有也能用（回退按 u+后6位 找）
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, index=True, nullable=True)
    password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    projects: Mapped[list["FitnessProject"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    profile: Mapped["UserProfile | None"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    posts: Mapped[list["Post"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class FitnessProject(Base):
    __tablename__ = "fitness_project"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    project_name: Mapped[str] = mapped_column(String(100), nullable=False)
    goal: Mapped[str] = mapped_column(String(100), nullable=False)
    height: Mapped[float] = mapped_column(Float, nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    gender: Mapped[str] = mapped_column(String(10), nullable=False)
    fit_level: Mapped[str] = mapped_column(String(50), nullable=False)
    injury: Mapped[str] = mapped_column(Text, default="", nullable=False)
    equipment: Mapped[str] = mapped_column(Text, default="", nullable=False)
    week_train_days: Mapped[int] = mapped_column(Integer, nullable=False)
    diet_taboo: Mapped[str] = mapped_column(Text, default="", nullable=False)
    system_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    user: Mapped["User"] = relationship(back_populates="projects")
    chats: Mapped[list["ChatHistory"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ChatHistory.id",
    )


class ChatHistory(Base):
    __tablename__ = "chat_history"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("fitness_project.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    references_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False)

    project: Mapped["FitnessProject"] = relationship(back_populates="chats")


class TrainingPlan(Base):
    __tablename__ = "training_plan"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "week_start",
            name="uk_training_plan_project_week",
        ),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("fitness_project.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    week_label: Mapped[str] = mapped_column(String(40), nullable=False)
    goal_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=0, nullable=False)
    title: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    summary: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    copied_from: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    days: Mapped[list["TrainingPlanDay"]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="TrainingPlanDay.day_index",
    )


class TrainingPlanDay(Base):
    __tablename__ = "training_plan_day"
    __table_args__ = (
        UniqueConstraint(
            "plan_id",
            "day_index",
            name="uk_training_plan_day_plan_day",
        ),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    plan_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("training_plan.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    day_index: Mapped[int] = mapped_column(DAY_INDEX_TYPE, nullable=False)
    day_label: Mapped[str] = mapped_column(String(10), nullable=False)
    focus: Mapped[str] = mapped_column(String(60), nullable=False)
    is_rest: Mapped[bool] = mapped_column(Boolean, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    plan: Mapped["TrainingPlan"] = relationship(back_populates="days")
    items: Mapped[list["TrainingPlanItem"]] = relationship(
        back_populates="day",
        cascade="all, delete-orphan",
        order_by="TrainingPlanItem.sort_order",
    )


class TrainingPlanItem(Base):
    __tablename__ = "training_plan_item"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    day_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("training_plan_day.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    exercise: Mapped[str] = mapped_column(String(60), nullable=False)
    sets: Mapped[int] = mapped_column(Integer, nullable=False)
    reps: Mapped[str] = mapped_column(String(20), nullable=False)
    rest_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str] = mapped_column(String(255), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)

    day: Mapped["TrainingPlanDay"] = relationship(back_populates="items")


class PlanCheckin(Base):
    __tablename__ = "plan_checkin"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    item_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("training_plan_item.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    completed_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class LlmCallLog(Base):
    """每次大模型调用的耗时与 token 用量，用于成本与性能统计。"""

    __tablename__ = "llm_call_log"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    scene: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # True 表示厂商没返回 usage，token 是本地估算值
    estimated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    project_id: Mapped[int | None] = mapped_column(ID_TYPE, nullable=True, index=True)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class UserProfile(Base):
    """社区展示资料。独立成表，create_all 能自动补建，不必给已有 user 表加列。"""

    __tablename__ = "user_profile"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    nickname: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    avatar: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    bio: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    update_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class Post(Base):
    __tablename__ = "post"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    images_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    # 计数字段在点赞/评论写入时与明细表一起更新，列表页不用做聚合查询。
    like_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, index=True, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="posts")
    likes: Mapped[list["PostLike"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
    )
    comments: Mapped[list["PostComment"]] = relationship(
        back_populates="post",
        cascade="all, delete-orphan",
        order_by="PostComment.id",
    )


class PostLike(Base):
    __tablename__ = "post_like"
    __table_args__ = (
        UniqueConstraint("post_id", "user_id", name="uk_post_like_post_user"),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("post.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    post: Mapped["Post"] = relationship(back_populates="likes")


class PostComment(Base):
    __tablename__ = "post_comment"

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    post_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("post.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    content: Mapped[str] = mapped_column(String(300), nullable=False)
    # 楼中楼：只做一层。parent_id 记的是“根评论”，回复请求本身记在 reply_to_*。
    parent_id: Mapped[int] = mapped_column(ID_TYPE, default=0, nullable=False, index=True)
    reply_to_user_id: Mapped[int] = mapped_column(ID_TYPE, default=0, nullable=False)
    reply_to_nickname: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )

    post: Mapped["Post"] = relationship(back_populates="comments")
    user: Mapped["User"] = relationship()


class UserFollow(Base):
    __tablename__ = "user_follow"
    __table_args__ = (
        UniqueConstraint(
            "follower_id",
            "followee_id",
            name="uk_user_follow_pair",
        ),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    follower_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    followee_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class DirectMessage(Base):
    __tablename__ = "direct_message"
    __table_args__ = (
        Index("idx_direct_message_to_id", "to_user_id", "id"),
    )

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    from_user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    to_user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(String(500), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class Booking(Base):
    """场馆预约。场馆来自高德，本地没有场馆表，所以名称/地址/坐标必须冗余。"""

    __tablename__ = "booking"
    __table_args__ = (Index("idx_booking_user_id_id", "user_id", "id"),)

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ID_TYPE,
        ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
    )
    place_id: Mapped[str] = mapped_column(String(64), nullable=False)
    place_name: Mapped[str] = mapped_column(String(100), nullable=False)
    place_address: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    place_lng: Mapped[float | None] = mapped_column(Float, nullable=True)
    place_lat: Mapped[float | None] = mapped_column(Float, nullable=True)
    booking_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    remark: Mapped[str | None] = mapped_column(String(100), nullable=True)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class AdminLog(Base):
    """后台写操作日志，只在数据库留痕，不做展示。"""

    __tablename__ = "admin_log"
    __table_args__ = (Index("idx_admin_log_create_time", "create_time"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    admin_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[int] = mapped_column(Integer, nullable=False)
    detail: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )


class SmsCode(Base):
    """演示用短信验证码，不接真实短信，验证码直接返回给前端。"""

    __tablename__ = "sms_code"
    __table_args__ = (Index("idx_sms_code_phone_id", "phone", "id"),)

    id: Mapped[int] = mapped_column(ID_TYPE, primary_key=True, autoincrement=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    code: Mapped[str] = mapped_column(String(6), nullable=False)
    expire_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, nullable=False
    )
