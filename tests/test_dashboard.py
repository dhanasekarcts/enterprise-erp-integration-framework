from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app import audit

client = TestClient(app)
AUTH = {'X-API-Key': 'test-only-not-a-real-key-12345'}
HEADERS = {**AUTH, 'Content-Type': 'application/xml'}
SAMPLE = (Path(__file__).resolve().parents[1] / 'samples' / 'sap-invoice.xml').read_bytes()


def test_dashboard_page():
    response = client.get('/dashboard')
    assert response.status_code == 200
    assert 'Operations Monitor' in response.text and '/v1/dashboard' in response.text
    assert AUTH['X-API-Key'] not in response.text
    assert response.headers['cache-control'] == 'no-store'
    assert "frame-ancestors 'none'" in response.headers['content-security-policy']


def test_dashboard_requires_key():
    assert client.get('/v1/dashboard').status_code == 401
    assert client.get('/v1/dashboard', headers={'X-API-Key': 'wrong'}).status_code == 401


def test_dashboard_empty():
    result = client.get('/v1/dashboard', headers=AUTH).json()
    assert result['metrics'] == {'total': 0, 'transformed': 0, 'failed': 0, 'avg_duration_ms': None}
    assert result['transactions'] == [] and result['errors'] == []


def test_dashboard_aggregates_real_requests():
    assert client.post('/v1/invoices/sap', content=SAMPLE, headers=HEADERS).status_code == 200
    assert client.post('/v1/invoices/sap', content=b'<broken>', headers=HEADERS).status_code == 422
    assert client.post('/v1/invoices/sap', content=b'bad', headers=AUTH).status_code == 415
    result = client.get('/v1/dashboard?limit=1', headers=AUTH).json()
    assert result['metrics']['total'] == 3
    assert result['metrics']['transformed'] == 1 and result['metrics']['failed'] == 2
    assert len(result['transactions']) == 1
    assert {r['error_code']: r['count'] for r in result['errors']} == {'CONTENT_TYPE': 1, 'VALIDATION_OR_MAPPING': 1}
    assert 'DEMO-1001' not in str(result) and AUTH['X-API-Key'] not in str(result)


def test_dashboard_average_and_limit():
    audit.record('a', 'sap', 'transformed', 200, None, 10)
    audit.record('b', 'infor', 'failed', 422, 'VALIDATION_OR_MAPPING', 20)
    assert client.get('/v1/dashboard', headers=AUTH).json()['metrics']['avg_duration_ms'] == 15
    assert client.get('/v1/dashboard?limit=101', headers=AUTH).status_code == 422


def test_dashboard_store_failure(monkeypatch, tmp_path):
    monkeypatch.setenv('ERP_DB_PATH', str(tmp_path))
    assert client.get('/v1/dashboard', headers=AUTH).status_code == 503
