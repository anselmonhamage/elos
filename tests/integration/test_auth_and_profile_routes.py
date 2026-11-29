"""Testes de integração de autenticação, gestão de perfil, uploads locais e /health."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from sqlalchemy.exc import OperationalError

from app.models import User


class TestHealthEndpoint:
    def test_health_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data == {"status": "ok", "service": "elos", "database": "ok"}

    def test_health_db_failure_returns_503(self, client):
        with patch("app.blueprints.main.db.session.execute", side_effect=OperationalError("SELECT 1", {}, Exception("down"))):
            resp = client.get("/health")
        assert resp.status_code == 503
        data = resp.get_json()
        assert data["status"] == "degraded"
        assert data["database"] == "error"


class TestRegisterAndLoginRoutes:
    def test_register_with_explicit_username_and_no_sensitive_leak(self, client, db):
        resp = client.post(
            "/register",
            data={
                "name": "Ana Silva",
                "username": "anasilva_dev",
                "email": "ana@elos.dev",
                "headline": "Backend Engineer · Python",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert data["success"] is True
        assert data["user"]["username"] == "anasilva_dev"
        assert "password_hash" not in data["user"]

        user = User.query.filter_by(email="ana@elos.dev").first()
        assert user is not None
        assert user.has_role("user")

    def test_register_without_username_auto_generates_and_sanitizes_xss(self, client, db):
        resp = client.post(
            "/register",
            json={
                "name": "<b>Carlos</b><script>alert(1)</script> Dev",
                "email": "carlos@elos.dev",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
        )
        assert resp.status_code == 201
        data = resp.get_json()
        assert "<script>" not in data["user"]["name"]
        assert "alert" not in data["user"]["name"]
        assert len(data["user"]["username"]) >= 3

    def test_register_rejects_duplicate_email_username_and_mismatch(self, client, create_user):
        create_user(name="Existente", email="dup@elos.dev", username="dup_dev")

        dup_email = client.post(
            "/register",
            data={
                "name": "Outro",
                "username": "outro_dev",
                "email": "dup@elos.dev",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
        )
        assert dup_email.status_code == 400
        assert dup_email.get_json()["success"] is False
        assert "e-mail" in dup_email.get_json()["error"].lower()

        dup_username = client.post(
            "/register",
            data={
                "name": "Outro",
                "username": "dup_dev",
                "email": "novo@elos.dev",
                "password": "Password123!",
                "confirm_password": "Password123!",
            },
        )
        assert dup_username.status_code == 400
        assert dup_username.get_json()["success"] is False
        assert "username" in dup_username.get_json()["error"].lower()

        mismatch = client.post(
            "/register",
            data={
                "name": "Outro",
                "email": "mismatch@elos.dev",
                "password": "Password123!",
                "confirm_password": "Different123!",
            },
        )
        assert mismatch.status_code == 400
        assert "coincidem" in mismatch.get_json()["error"].lower()

    def test_login_by_email_and_username_and_invalid_and_suspended(self, client, db, create_user):
        user = create_user(name="Bruno Costa", email="bruno@elos.test", username="bruno_dev")

        # Login por e-mail (FormData)
        resp_email = client.post(
            "/login",
            data={"email": "bruno@elos.test", "password": "SenhaSegura123!", "remember_me": "y"},
        )
        assert resp_email.status_code == 200
        payload = resp_email.get_json()
        assert payload["success"] is True
        assert payload["user"]["username"] == "bruno_dev"
        assert "password_hash" not in payload["user"]

        # Logout redireciona para /
        logout_resp = client.get("/logout")
        assert logout_resp.status_code == 302
        assert logout_resp.headers["Location"].endswith("/")

        # Login por @username (JSON)
        resp_handle = client.post(
            "/login",
            json={"email": "@bruno_dev", "password": "SenhaSegura123!"},
        )
        assert resp_handle.status_code == 200
        assert resp_handle.get_json()["user"]["username"] == "bruno_dev"

        # Senha inválida -> 401
        bad_pw = client.post(
            "/login",
            json={"email": "bruno@elos.test", "password": "WrongPassword!"},
        )
        assert bad_pw.status_code == 401
        assert bad_pw.get_json()["success"] is False

        # Conta suspensa -> 403
        user.is_active_account = False
        db.session.commit()
        suspended = client.post(
            "/login",
            json={"email": "bruno@elos.test", "password": "SenhaSegura123!"},
        )
        assert suspended.status_code == 403
        assert suspended.get_json()["success"] is False

    def test_logout_requires_authentication(self, client):
        resp = client.get("/logout")
        assert resp.status_code == 302


class TestProfileRoutes:
    def test_profile_routes_require_auth(self, client):
        assert client.post("/profile/update", json={"name": "Guest"}).status_code == 401
        assert client.post("/profile/password", json={"current_password": "a", "new_password": "b"}).status_code == 401
        assert client.post("/profile/delete", json={}).status_code == 401

    def test_profile_update_fields_privacy_and_local_png_avatar(
        self, app, client, db, create_user, login_as, sample_image_bytes
    ):
        user = create_user(name="Clara Dev", email="clara@elos.test", username="clara_dev")
        assert login_as("clara@elos.test").status_code == 200

        # Upload de avatar PNG válido + ativação de conta privada via checkbox "y"
        resp = client.post(
            "/profile/update",
            data={
                "name": "Clara Mendes",
                "username": "claramendes",
                "headline": "Staff Engineer <script>alert(1)</script>",
                "bio": "Construindo sistemas distribuídos.",
                "tech_stack": "Python, Flask, PostgreSQL",
                "location": "Maputo",
                "github_url": "https://github.com/claramendes",
                "birthday_day": "15",
                "birthday_month": "6",
                "is_private_account": "y",
                "profile_image": (sample_image_bytes("PNG"), "avatar.png"),
            },
            content_type="multipart/form-data",
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["success"] is True
        assert data["name"] == "Clara Mendes"
        assert data["username"] == "claramendes"
        assert data["profile_image"].startswith("/static/uploads/avatars/")
        assert "<script>" not in data["user"]["headline"]
        assert data["user"]["is_private_account"] is True

        # Verifica ficheiro guardado localmente em disco
        rel_path = data["profile_image"].replace("/static/uploads/", "")
        saved_file = Path(app.config["UPLOAD_FOLDER"]) / rel_path
        assert saved_file.is_file()

        # Desativar conta privada ao submeter formulário sem checkbox
        resp_public = client.post(
            "/profile/update",
            data={
                "name": "Clara Mendes",
                "headline": "Staff Engineer",
                "bio": "Agora pública.",
                "tech_stack": "Python, Flask",
            },
        )
        assert resp_public.status_code == 200
        db.session.refresh(user)
        assert user.is_private_account is False

        # Rejeita ficheiro PNG corrompido (payload malicioso disfarçado)
        corrupt = client.post(
            "/profile/update",
            data={
                "name": "Clara Mendes",
                "profile_image": (BytesIO(b"not a real png <script>xss</script>"), "fake.png"),
            },
            content_type="multipart/form-data",
        )
        assert corrupt.status_code == 400
        assert corrupt.get_json()["success"] is False

    def test_change_password_and_relogin(self, client, create_user, login_as):
        create_user(name="Diego Dev", email="diego@elos.test", username="diego_dev")
        assert login_as("diego@elos.test").status_code == 200

        # Senha atual errada
        bad_curr = client.post(
            "/profile/password",
            json={
                "current_password": "WrongPassword!",
                "new_password": "NovaSenha456!",
                "confirm_password": "NovaSenha456!",
            },
        )
        assert bad_curr.status_code == 400

        # Confirmação não coincide
        bad_confirm = client.post(
            "/profile/password",
            json={
                "current_password": "SenhaSegura123!",
                "new_password": "NovaSenha456!",
                "confirm_password": "OutroValor789!",
            },
        )
        assert bad_confirm.status_code == 400

        # Alteração válida
        ok_resp = client.post(
            "/profile/password",
            data={
                "current_password": "SenhaSegura123!",
                "new_password": "NovaSenha456!",
                "confirm_password": "NovaSenha456!",
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.get_json()["success"] is True

        # Logout e login com nova senha
        client.get("/logout")
        assert login_as("diego@elos.test", "SenhaSegura123!").status_code == 401
        assert login_as("diego@elos.test", "NovaSenha456!").status_code == 200

    def test_delete_account_cleans_user_and_logs_out(self, app, client, db, create_user, login_as, sample_image_bytes):
        user = create_user(name="Eva Dev", email="eva@elos.test", username="eva_dev")
        user_id = user.id
        assert login_as("eva@elos.test").status_code == 200

        # Upload de avatar para validar limpeza ao apagar conta
        up = client.post(
            "/profile/update",
            data={
                "name": "Eva Dev",
                "profile_image": (sample_image_bytes("PNG"), "eva.png"),
            },
            content_type="multipart/form-data",
        )
        avatar_rel = up.get_json()["profile_image"].replace("/static/uploads/", "")
        avatar_path = Path(app.config["UPLOAD_FOLDER"]) / avatar_rel
        assert avatar_path.is_file()

        # Senha incorreta opcional é rejeitada
        bad_del = client.post("/profile/delete", json={"password": "WrongPassword!"})
        assert bad_del.status_code == 400

        # Eliminação válida
        del_resp = client.post("/profile/delete", json={"password": "SenhaSegura123!"})
        assert del_resp.status_code == 200
        assert del_resp.get_json()["success"] is True
        assert db.session.get(User, user_id) is None
        assert not avatar_path.exists()

        # Sessão encerrada: rota protegida agora retorna 401
        assert client.post("/profile/update", json={"name": "Still Logged?"}).status_code == 401
