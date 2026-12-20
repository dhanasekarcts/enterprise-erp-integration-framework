import pytest


@pytest.fixture(autouse=True)
def isolated_demo_settings(monkeypatch, tmp_path):
    monkeypatch.setenv('ERP_API_KEY', 'test-only-not-a-real-key-12345')
    monkeypatch.setenv('ERP_DB_PATH', str(tmp_path / 'transactions.db'))
    monkeypatch.setenv('ERP_AI_PROVIDER', 'offline')
