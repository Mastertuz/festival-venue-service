"""ПР14: секретный ключ не хранится в репозитории."""

import stat

from django.conf import settings

from venue_service.secrets import ENV_NAME, load_secret_key


def test_environment_variable_has_priority(tmp_path, monkeypatch):
    monkeypatch.setenv(ENV_NAME, "key-from-environment")
    assert load_secret_key(tmp_path / ".secret_key") == "key-from-environment"
    assert not (tmp_path / ".secret_key").exists()


def test_key_file_is_created_once_and_private(tmp_path, monkeypatch):
    monkeypatch.delenv(ENV_NAME, raising=False)
    path = tmp_path / ".secret_key"
    first = load_secret_key(path)
    assert len(first) >= 50
    assert load_secret_key(path) == first
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_settings_file_has_no_literal_key_and_gitignore_hides_local_files():
    source = (settings.BASE_DIR / "venue_service" / "settings.py").read_text(encoding="utf-8")
    assert "django-insecure" not in source
    ignored = (settings.BASE_DIR / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {".secret_key", "sent_emails/", "db.sqlite3", "db.sqlite3.*"} <= set(ignored)
