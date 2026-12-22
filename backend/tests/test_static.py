from fastapi.testclient import TestClient

from app import main


def test_built_frontend_does_not_hide_the_api(tmp_path, monkeypatch, api):
    assert api.get("/health").json() == {"status": "ok"}
    assert api.get("/").status_code == 404  # development, Vite serves the frontend

    (tmp_path / "index.html").write_text("<title>JanFinance</title>")
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path)
    with TestClient(main.create_app(api.app.state.engine), base_url="http://localhost") as client:
        assert "JanFinance" in client.get("/").text
        assert client.get("/api/accounts").json() == []
        assert client.get("/api/nothing").status_code == 404
