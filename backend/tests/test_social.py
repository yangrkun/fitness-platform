"""社区动态与个人主页的接口测试。

覆盖「改一行就可能静默坏掉」的约定：空内容拒绝、越权删除 404、点赞幂等、
评论计数、分页游标、主页默认资料、上传类型校验。
"""

from io import BytesIO
from pathlib import Path

from PIL import Image


def _create_post(client, headers, content="练完了", images=None):
    return client.post(
        "/api/post/create",
        json={"content": content, "images": images or []},
        headers=headers,
    )


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (60, 40), (23, 105, 74)).save(buffer, "PNG")
    return buffer.getvalue()


def test_create_text_post(client, auth_headers):
    response = _create_post(client, auth_headers, "今天练腿")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["content"] == "今天练腿"
    assert data["images"] == []
    assert data["like_count"] == 0
    assert data["is_mine"] is True
    assert data["author"]["nickname"] == "alice"


def test_empty_post_rejected(client, auth_headers):
    response = _create_post(client, auth_headers, "   ")
    assert response.status_code == 400


def test_post_image_url_must_be_local(client, auth_headers):
    response = _create_post(client, auth_headers, "图", ["https://evil.example/x.jpg"])
    assert response.status_code == 400

    ok = _create_post(client, auth_headers, "图", ["/api/uploads/abc.jpg"])
    assert ok.status_code == 200
    assert ok.json()["data"]["images"] == ["/api/uploads/abc.jpg"]


def test_too_many_images_rejected(client, auth_headers):
    images = [f"/api/uploads/{index}.jpg" for index in range(10)]
    assert _create_post(client, auth_headers, "十张", images).status_code == 400


def test_feed_order_filter_and_paging(client, auth_headers, make_user):
    bob = make_user("bob")
    first = _create_post(client, auth_headers, "第一条").json()["data"]
    second = _create_post(client, bob, "第二条").json()["data"]

    feed = client.get("/api/post/list", headers=auth_headers).json()["data"]
    assert [item["id"] for item in feed["items"]] == [second["id"], first["id"]]
    assert feed["items"][0]["is_mine"] is False

    older = client.get(
        f"/api/post/list?before_id={second['id']}", headers=auth_headers
    ).json()["data"]
    assert [item["id"] for item in older["items"]] == [first["id"]]
    assert older["has_more"] is False

    only_bob = client.get(
        f"/api/post/list?user_id={second['author']['id']}", headers=auth_headers
    ).json()["data"]
    assert [item["id"] for item in only_bob["items"]] == [second["id"]]


def test_like_is_idempotent_and_unlike(client, auth_headers, make_user):
    post = _create_post(client, auth_headers, "求赞").json()["data"]
    bob = make_user("bob")

    first = client.post("/api/post/like", json={"post_id": post["id"]}, headers=bob)
    second = client.post("/api/post/like", json={"post_id": post["id"]}, headers=bob)
    assert first.json()["data"]["like_count"] == 1
    assert second.json()["data"]["like_count"] == 1

    detail = client.get(f"/api/post/detail/{post['id']}", headers=bob).json()["data"]
    assert detail["liked"] is True
    assert detail["like_count"] == 1

    removed = client.delete(
        f"/api/post/like?post_id={post['id']}", headers=bob
    ).json()["data"]
    assert removed == {"post_id": post["id"], "liked": False, "like_count": 0}


def test_like_missing_post_404(client, auth_headers):
    assert (
        client.post("/api/post/like", json={"post_id": 9999}, headers=auth_headers).status_code
        == 404
    )


def test_comment_count_and_order(client, auth_headers, make_user):
    post = _create_post(client, auth_headers, "问个问题").json()["data"]
    bob = make_user("bob")

    first = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "先深蹲"},
        headers=auth_headers,
    )
    assert first.status_code == 200

    second = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "先硬拉"},
        headers=bob,
    )
    assert second.json()["data"]["can_delete"] is True  # 自己的评论

    carol = make_user("carol")
    as_carol = client.get(
        f"/api/post/comment/list?post_id={post['id']}", headers=carol
    ).json()["data"]
    assert all(item["can_delete"] is False for item in as_carol["items"])
    assert (
        client.delete(
            f"/api/post/comment/{second.json()['data']['id']}", headers=carol
        ).status_code
        == 404
    )

    listing = client.get(
        f"/api/post/comment/list?post_id={post['id']}", headers=bob
    ).json()["data"]
    assert [item["content"] for item in listing["items"]] == ["先深蹲", "先硬拉"]

    detail = client.get(f"/api/post/detail/{post['id']}", headers=auth_headers).json()["data"]
    assert detail["comment_count"] == 2

    # 动态作者可以删别人的评论
    comment_id = second.json()["data"]["id"]
    assert (
        client.delete(f"/api/post/comment/{comment_id}", headers=auth_headers).status_code
        == 200
    )
    detail = client.get(f"/api/post/detail/{post['id']}", headers=auth_headers).json()["data"]
    assert detail["comment_count"] == 1


def test_reply_comment_keeps_one_level(client, auth_headers, make_user):
    post = _create_post(client, auth_headers, "楼中楼测试").json()["data"]
    bob = make_user("bob")
    carol = make_user("carol")

    root = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "根评论"},
        headers=bob,
    ).json()["data"]

    # carol 回复根评论：parent_id 指向根，reply_to 是 bob
    reply = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "回复一层", "parent_id": root["id"]},
        headers=carol,
    ).json()["data"]
    assert reply["parent_id"] == root["id"]
    assert reply["reply_to_nickname"]

    # bob 再回复 carol 的回复：仍然挂在根评论上，只记被回复人，不出现第二层
    deeper = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "回复两层", "parent_id": reply["id"]},
        headers=bob,
    ).json()["data"]
    assert deeper["parent_id"] == root["id"]
    assert deeper["reply_to_nickname"]

    items = client.get(
        f"/api/post/comment/list?post_id={post['id']}", headers=auth_headers
    ).json()["data"]["items"]
    assert len(items) == 3
    assert [item["parent_id"] for item in items].count(root["id"]) == 2


def test_reply_missing_comment_404(client, auth_headers):
    post = _create_post(client, auth_headers, "回复不存在的评论").json()["data"]
    resp = client.post(
        "/api/post/comment",
        json={"post_id": post["id"], "content": "乱回", "parent_id": 999999},
        headers=auth_headers,
    )
    assert resp.status_code == 404


def test_cannot_delete_other_post(client, auth_headers, make_user):
    post = _create_post(client, auth_headers, "我的").json()["data"]
    bob = make_user("bob")

    assert client.delete(f"/api/post/{post['id']}", headers=bob).status_code == 404
    assert client.delete(f"/api/post/{post['id']}", headers=auth_headers).status_code == 200
    assert (
        client.get(f"/api/post/detail/{post['id']}", headers=auth_headers).status_code
        == 404
    )


def test_profile_defaults_and_update(client, auth_headers):
    data = client.get("/api/user/profile", headers=auth_headers).json()["data"]
    assert data["nickname"] == "alice"
    assert data["is_me"] is True
    assert data["post_count"] == 0

    saved = client.put(
        "/api/user/profile",
        json={"nickname": "小爱", "bio": "每周四练", "avatar": ""},
        headers=auth_headers,
    )
    assert saved.status_code == 200

    data = client.get("/api/user/profile", headers=auth_headers).json()["data"]
    assert data["nickname"] == "小爱"
    assert data["bio"] == "每周四练"


def test_public_profile_hides_private_stats(client, auth_headers, make_user):
    bob = make_user("bob")
    bob_profile = client.get("/api/user/profile", headers=bob).json()["data"]

    viewed = client.get(
        f"/api/user/{bob_profile['id']}/profile", headers=auth_headers
    ).json()["data"]
    assert viewed["is_me"] is False
    assert "week_checkins" not in viewed
    assert "project_count" not in viewed
    assert viewed["nickname"] == "bob"


def test_avatar_must_be_local(client, auth_headers):
    response = client.put(
        "/api/user/profile",
        json={"nickname": "小爱", "bio": "", "avatar": "http://evil/x.png"},
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_upload_image(client, auth_headers, tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    response = client.post(
        "/api/upload/image",
        files={"file": ("shot.png", _png_bytes(), "image/png")},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["url"].startswith("/api/uploads/")
    saved = Path(settings.upload_dir) / data["url"].rsplit("/", 1)[-1]
    assert saved.exists()
    assert Image.open(saved).format == "JPEG"


def test_upload_rejects_non_image(client, auth_headers, tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    response = client.post(
        "/api/upload/image",
        files={"file": ("note.txt", b"hello", "text/plain")},
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_social_requires_login(client):
    assert client.get("/api/post/list").status_code == 401
    assert client.get("/api/user/profile").status_code == 401