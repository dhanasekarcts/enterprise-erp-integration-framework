import os
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
AUTH = {'X-API-Key': 'test-only-not-a-real-key-12345'}
HEADERS = {**AUTH, 'Content-Type': 'application/xml'}
SAMPLE = (Path(__file__).resolve().parents[1] / 'samples' / 'sap-invoice.xml').read_bytes()


def test_missing_key():
    assert client.post('/v1/invoices/sap', content=SAMPLE).status_code == 401


def test_wrong_key():
    assert client.post('/v1/invoices/sap', content=SAMPLE, headers={'X-API-Key': 'wrong'}).status_code == 401


def test_unconfigured_key(monkeypatch):
    monkeypatch.delenv('ERP_API_KEY')
    assert client.post('/v1/invoices/sap', content=SAMPLE, headers=HEADERS).status_code == 503
    assert client.get('/health').status_code == 200


def test_transactions_protected():
    assert client.get('/v1/transactions').status_code == 401


def test_success_and_failure_persisted():
    good = client.post('/v1/invoices/sap', content=SAMPLE, headers=HEADERS)
    bad = client.post('/v1/invoices/sap', content=b'<broken>', headers=HEADERS)
    rows = client.get('/v1/transactions', headers=AUTH).json()['transactions']
    assert good.status_code == 200 and bad.status_code == 422
    assert len(rows) == 2
    by_id = {r['correlation_id']: r for r in rows}
    assert by_id[good.json()['correlation_id']]['status'] == 'transformed'
    failed = by_id[bad.json()['detail']['correlation_id']]
    assert failed['error_code'] == 'VALIDATION_OR_MAPPING' and failed['http_status'] == 422
    assert 'DEMO-1001' not in str(rows) and 'CUST-001' not in str(rows)
    assert AUTH['X-API-Key'] not in str(rows)


def test_limit_validation_and_order():
    for _ in range(2):
        client.post('/v1/invoices/sap', content=SAMPLE, headers=HEADERS)
    assert len(client.get('/v1/transactions?limit=1', headers=AUTH).json()['transactions']) == 1
    assert client.get('/v1/transactions?limit=101', headers=AUTH).status_code == 422


def test_unauthorized_does_not_write():
    client.post('/v1/invoices/sap', content=SAMPLE)
    assert client.get('/v1/transactions', headers=AUTH).json()['transactions'] == []


def test_store_failure_is_not_success(monkeypatch, tmp_path):
    directory = tmp_path / 'directory'
    directory.mkdir()
    monkeypatch.setenv('ERP_DB_PATH', str(directory))
    assert client.post('/v1/invoices/sap', content=SAMPLE, headers=HEADERS).status_code == 503
    assert client.get('/v1/transactions', headers=AUTH).status_code == 503
