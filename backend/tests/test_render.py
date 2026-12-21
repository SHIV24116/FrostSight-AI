from fastapi.testclient import TestClient

from app import render


def test_render_app_serves_spa_routes_and_static_files(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<main>FrostSight</main>")
    (tmp_path / "app.js").write_text("window.ready = true;")
    monkeypatch.setattr(render, "FRONTEND_DIST", tmp_path)
    client = TestClient(render.app)

    assert client.get("/monitor/live").text == "<main>FrostSight</main>"
    assert client.get("/app.js").text == "window.ready = true;"
    assert client.get("/api/not-a-route").status_code == 404


def test_render_app_rejects_paths_outside_frontend(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<main>FrostSight</main>")
    outside = tmp_path.parent / "secret.txt"
    outside.write_text("not public")
    monkeypatch.setattr(render, "FRONTEND_DIST", tmp_path)

    response = TestClient(render.app).get("/../secret.txt")
    assert response.text == "<main>FrostSight</main>"
