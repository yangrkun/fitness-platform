"""P6 场馆预约：创建、过期、同日重复、分页、权限、重复取消、动态 finished。"""

from datetime import datetime, timedelta

from app.models import Booking

PLACE_ID = "B0TEST0001"


def _future(days: int = 1, hour: int = 10) -> datetime:
    day = datetime.now() + timedelta(days=days)
    return day.replace(hour=hour, minute=0, second=0, microsecond=0)


def _payload(**overrides) -> dict:
    data = {
        "place_id": PLACE_ID,
        "place_name": "利波健身休闲",
        "place_address": "青园街51-36524号人民广场(东南角)",
        "place_lng": 114.515675,
        "place_lat": 38.043425,
        "booking_time": _future().isoformat(timespec="seconds"),
        "remark": "带毛巾",
    }
    data.update(overrides)
    return data


def test_create_booking_success(client, auth_headers, session_factory):
    response = client.post("/api/booking", json=_payload(), headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["msg"] == "预约成功"
    data = response.json()["data"]
    assert data["place_id"] == PLACE_ID
    assert data["place_name"] == "利波健身休闲"
    assert data["place_lng"] == 114.515675
    assert data["status"] == "pending"
    assert data["remark"] == "带毛巾"

    db = session_factory()
    try:
        booking = db.query(Booking).one()
        assert booking.place_address == "青园街51-36524号人民广场(东南角)"
        assert booking.status == "pending"
    finally:
        db.close()


def test_create_booking_in_past(client, auth_headers):
    past = (datetime.now() - timedelta(hours=1)).isoformat(timespec="seconds")

    response = client.post(
        "/api/booking", json=_payload(booking_time=past), headers=auth_headers
    )

    assert response.status_code == 400
    assert response.json()["msg"] == "预约时间已过"


def test_create_booking_same_place_same_day_conflicts(client, auth_headers):
    first = client.post(
        "/api/booking",
        json=_payload(booking_time=_future(hour=10).isoformat(timespec="seconds")),
        headers=auth_headers,
    )
    assert first.status_code == 200

    second = client.post(
        "/api/booking",
        json=_payload(booking_time=_future(hour=18).isoformat(timespec="seconds")),
        headers=auth_headers,
    )

    assert second.status_code == 409
    assert second.json()["msg"] == "这天已经约过了"


def test_my_bookings_pagination(client, auth_headers):
    for day in (1, 2, 3):
        response = client.post(
            "/api/booking",
            json=_payload(
                place_id=f"{PLACE_ID}-{day}",
                booking_time=_future(days=day).isoformat(timespec="seconds"),
            ),
            headers=auth_headers,
        )
        assert response.status_code == 200

    first_page = client.get(
        "/api/booking/mine", params={"limit": 2}, headers=auth_headers
    )
    assert first_page.status_code == 200
    assert first_page.json()["msg"] == "查询成功"
    page_data = first_page.json()["data"]
    assert len(page_data["items"]) == 2
    assert page_data["has_more"] is True

    second_page = client.get(
        "/api/booking/mine",
        params={"limit": 2, "before_id": page_data["items"][-1]["id"]},
        headers=auth_headers,
    )
    assert second_page.status_code == 200
    second_data = second_page.json()["data"]
    assert len(second_data["items"]) == 1
    assert second_data["has_more"] is False


def test_cancel_others_booking_not_found(client, make_user, auth_headers):
    created = client.post("/api/booking", json=_payload(), headers=auth_headers)
    booking_id = created.json()["data"]["id"]
    other_headers = make_user("bob")

    response = client.post(
        f"/api/booking/{booking_id}/cancel", headers=other_headers
    )

    assert response.status_code == 404
    assert response.json()["msg"] == "预约不存在"


def test_cancel_twice_rejected(client, auth_headers):
    created = client.post("/api/booking", json=_payload(), headers=auth_headers)
    booking_id = created.json()["data"]["id"]

    first = client.post(f"/api/booking/{booking_id}/cancel", headers=auth_headers)
    assert first.status_code == 200
    assert first.json()["msg"] == "已取消预约"
    assert first.json()["data"]["status"] == "cancelled"

    second = client.post(f"/api/booking/{booking_id}/cancel", headers=auth_headers)

    assert second.status_code == 400
    assert second.json()["msg"] == "只有待使用的预约可以取消"


def test_expired_pending_shows_finished_without_db_update(
    client, auth_headers, session_factory
):
    created = client.post("/api/booking", json=_payload(), headers=auth_headers)
    booking_id = created.json()["data"]["id"]

    db = session_factory()
    try:
        db.query(Booking).filter(Booking.id == booking_id).update(
            {"booking_time": datetime.now() - timedelta(hours=1)}
        )
        db.commit()
    finally:
        db.close()

    response = client.get("/api/booking/mine", headers=auth_headers)

    assert response.status_code == 200
    item = response.json()["data"]["items"][0]
    assert item["status"] == "finished"

    db = session_factory()
    try:
        # 展示态不影响落库状态，仍然保持 pending
        assert db.get(Booking, booking_id).status == "pending"
    finally:
        db.close()
