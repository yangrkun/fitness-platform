"""接口层测试的公共夹具。

设计要点：
1. 数据库用临时文件里的 SQLite，跑完即删；不碰本地/容器里的 MySQL。
2. 用 app.dependency_overrides 替换 get_db，接口代码零改动。
3. TestClient 不用 with 语法进入，避免触发 lifespan（那里会连 MySQL 并初始化向量库）。
4. 欢迎语与外呼模型一律打桩，测试不依赖外网、不带 API Key。
"""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import User
from app.security import create_access_token, hash_password
from app.services import captcha as captcha_service
from app import metrics

PROJECT_PAYLOAD = {
    "project_name": "增肌 12 周",
    "goal": "增肌",
    "height": 178,
    "weight": 70,
    "age": 28,
    "gender": "男",
    "fit_level": "新手",
    "injury": "",
    "equipment": "哑铃、卧推凳",
    "week_train_days": 4,
    "diet_taboo": "不吃香菜",
}


@pytest.fixture(autouse=True)
def _clean_captcha_state():
    captcha_service.reset_all()
    yield
    captcha_service.reset_all()


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'api_test.db'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    yield factory
    engine.dispose()


@pytest.fixture()
def client(session_factory, monkeypatch):
    # 新建项目会自动生成欢迎语，这里换成固定文案，避免真实外呼
    monkeypatch.setattr(
        "app.services.chat_service.chat_completion",
        lambda *args, **kwargs: "你好，我是你的 AI 教练。",
    )
    # 成本统计落库也指向临时库，测试不碰真实 MySQL
    monkeypatch.setattr(metrics, "_session_factory", session_factory)

    def _override_get_db():
        db: Session = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def make_user(session_factory):
    """直接建用户并签发 token，省去登录流程。"""

    def _make(username: str = "alice", password: str = "Test123456") -> dict[str, str]:
        db = session_factory()
        try:
            user = User(username=username, password=hash_password(password))
            db.add(user)
            db.commit()
            db.refresh(user)
            token = create_access_token(user.id, user.username)
        finally:
            db.close()
        return {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture()
def auth_headers(make_user):
    return make_user("alice")


def current_week_start() -> date:
    today = date.today()
    return today - timedelta(days=today.weekday())