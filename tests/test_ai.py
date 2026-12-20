import json
import httpx
from fastapi.testclient import TestClient
from app.main import app
from app import ai, audit

client = TestClient(app)
AUTH = {'X-API-Key': 'test-only-not-a-real-key-12345'}
PATH = '/v1/transactions/demo/analyze'


def failure():
    audit.record('demo', 'sap', 'failed', 422, 'VALIDATION_OR_MAPPING', 2)


def test_ai_requires_auth():
    assert client.post(PATH).status_code == 401


def test_ai_missing_transaction():
    assert client.post(PATH, headers=AUTH).status_code == 404


def test_ai_success_not_analyzed():
    audit.record('demo', 'sap', 'transformed', 200, None, 2)
    assert client.post(PATH, headers=AUTH).status_code == 409


def test_ai_unconfigured(monkeypatch):
    failure()
    monkeypatch.setenv('ERP_AI_PROVIDER', 'openai')
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    assert client.post(PATH, headers=AUTH).status_code == 503


def test_ai_response_and_data_minimization(monkeypatch):
    failure()
    monkeypatch.setenv('ERP_AI_PROVIDER', 'openai')
    monkeypatch.setenv('OPENAI_API_KEY', 'fake-test-key')
    result = {'probable_cause': 'Possibly invalid XML', 'recommended_checks': ['Check XML structure'], 'potential_impact': 'Transformation failed', 'uncertainty': 'Exact cause unknown'}
    def fake_post(url, **kw):
        assert url == 'https://api.openai.com/v1/responses'
        assert json.loads(kw['json']['input']) == {'source':'sap','http_status':422,'error_category':'VALIDATION_OR_MAPPING'}
        assert kw['json']['store'] is False and kw['json']['text']['format']['strict'] is True
        assert 'fake-test-key' not in str(kw['json']) and 'demo' not in kw['json']['input']
        return httpx.Response(200, request=httpx.Request('POST',url), json={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(result)}]}]})
    monkeypatch.setattr(ai.httpx, 'post', fake_post)
    resp = client.post(PATH, headers=AUTH)
    assert resp.status_code == 200 and resp.json()['analysis'] == result
    assert audit.lookup('demo')['status'] == 'failed'


def test_ai_upstream_error(monkeypatch):
    failure()
    monkeypatch.setenv('ERP_AI_PROVIDER', 'openai')
    monkeypatch.setenv('OPENAI_API_KEY','fake-test-key')
    def fake_post(*args, **kwargs):
        raise httpx.ConnectError('secret diagnostic detail')
    monkeypatch.setattr(ai.httpx,'post',fake_post)
    resp = client.post(PATH, headers=AUTH)
    assert resp.status_code == 503 and 'secret diagnostic detail' not in resp.text


def test_ai_invalid_model_output(monkeypatch):
    failure()
    monkeypatch.setenv('ERP_AI_PROVIDER', 'openai')
    monkeypatch.setenv('OPENAI_API_KEY','fake-test-key')
    def fake_post(url, **kwargs):
        return httpx.Response(200, request=httpx.Request('POST',url), json={'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{}'}]}]})
    monkeypatch.setattr(ai.httpx,'post',fake_post)
    assert client.post(PATH, headers=AUTH).status_code == 503
