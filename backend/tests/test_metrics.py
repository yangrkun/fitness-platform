"""大模型成本与耗时统计：落库与聚合接口。"""

from datetime import datetime, timedelta

import pytest

from app import metrics
from app.models import LlmCallLog


@pytest.fixture()
def wired(session_factory, monkeypatch):
    """把统计落库指向临时库。"""

    monkeypatch.setattr(metrics, "_session_factory", session_factory)
    return session_factory


def _seed(session_factory, rows):
    db = session_factory()
    try:
        for row in rows:
            db.add(LlmCallLog(**row))
        db.commit()
    finally:
        db.close()


def test_record_writes_row(wired):
    metrics.record_llm_call(
        scene="chat",
        model="test-model",
        prompt_tokens=100,
        completion_tokens=40,
        duration_ms=1234,
        project_id=7,
    )

    db = wired()
    try:
        row = db.query(LlmCallLog).one()
        assert row.scene == "chat"
        assert row.total_tokens == 140
        assert row.duration_ms == 1234
        assert row.success is True
        assert row.estimated is False
        assert row.project_id == 7
    finally:
        db.close()


def test_record_swallows_errors():
    # 落库目标不可用时只记日志，不能影响业务流程
    metrics.record_llm_call(
        scene="chat",
        model="m",
        prompt_tokens=1,
        completion_tokens=1,
        duration_ms=1,
    )


def test_summarize_groups_by_scene(wired):
    now = datetime.now()
    _seed(
        wired,
        [
            dict(scene="chat", model="m", prompt_tokens=100, completion_tokens=20,
                 total_tokens=120, duration_ms=1000, create_time=now),
            dict(scene="chat", model="m", prompt_tokens=200, completion_tokens=30,
                 total_tokens=230, duration_ms=3000, create_time=now),
            dict(scene="plan", model="m", prompt_tokens=500, completion_tokens=400,
                 total_tokens=900, duration_ms=9000, estimated=True, create_time=now),
            dict(scene="plan", model="m", prompt_tokens=10, completion_tokens=10,
                 total_tokens=20, duration_ms=1000, create_time=now - timedelta(days=10)),
        ],
    )

    db = wired()
    try:
        summary = metrics.summarize(db, days=7)
    finally:
        db.close()

    assert summary["window"]["calls"] == 3
    assert summary["window"]["total_tokens"] == 1250
    assert summary["window"]["avg_duration_ms"] == 4333
    assert summary["window"]["estimated_calls"] == 1

    by_scene = {item["scene"]: item for item in summary["by_scene"]}
    assert by_scene["chat"]["calls"] == 2
    assert by_scene["chat"]["tokens"] == 350
    assert by_scene["chat"]["avg_duration_ms"] == 2000
    assert by_scene["plan"]["calls"] == 1
    # 10 天前那条被 7 天窗口排除
    assert summary["today"]["calls"] >= 0


def test_stats_endpoint_requires_auth(client):
    assert client.get("/api/llm/stats").status_code == 401


def test_stats_endpoint_returns_aggregates(client, auth_headers, wired):
    _seed(
        wired,
        [
            dict(scene="welcome", model="m", prompt_tokens=30, completion_tokens=10,
                 total_tokens=40, duration_ms=800, create_time=datetime.now()),
        ],
    )

    body = client.get("/api/llm/stats?days=7", headers=auth_headers).json()["data"]

    assert body["range_days"] == 7
    assert body["window"]["calls"] == 1
    assert body["window"]["total_tokens"] == 40
    assert body["by_scene"][0]["scene"] == "welcome"


def test_stats_endpoint_rejects_bad_days(client, auth_headers):
    assert client.get("/api/llm/stats?days=90", headers=auth_headers).status_code == 400