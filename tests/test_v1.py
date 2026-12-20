import httpx
from fastapi.testclient import TestClient
from app.main import app
from app import ai, audit
client = TestClient(app)
AUTH = {'X-API-Key': 'test-only-not-a-real-key-12345'}

def test_demo_and_offline_review(monkeypatch):
    def deny(*args, **kwargs):
        raise AssertionError('Offline mode must not call an LLM')
    monkeypatch.setattr(ai.httpx, 'post', deny)
    assert client.get('/v1/demo/samples').status_code == 401
    samples = client.get('/v1/demo/samples', headers=AUTH).json()['samples']
    results = [client.post('/v1/invoices/'+s['source'], content=s['xml'], headers={**AUTH,'Content-Type':'application/xml'}) for s in samples]
    assert [r.status_code for r in results] == [200,200,422]
    cid = results[-1].json()['detail']['correlation_id']
    path = '/v1/transactions/'+cid
    answer = client.post(path+'/analyze', headers=AUTH).json()
    assert answer['provider']=='offline' and answer['knowledge_reference']=='KB-003'
    assert client.post(path+'/review',json={'decision':'reviewed'}).status_code == 401
    assert client.post(path+'/review',headers=AUTH,json={'decision':'replay'}).status_code == 422
    assert client.post(path+'/review',headers=AUTH,json={'decision':'reviewed'}).status_code == 200
    assert client.post(path+'/review',headers=AUTH,json={'decision':'needs_investigation'}).status_code == 200
    row = next(r for r in client.get('/v1/dashboard',headers=AUTH).json()['transactions'] if r['correlation_id']==cid)
    assert row['review_status']=='needs_investigation' and row['status']=='failed'

def test_ollama_mock(monkeypatch):
    import json
    audit.record('demo','sap','failed',422,'VALIDATION_OR_MAPPING',5)
    monkeypatch.setenv('ERP_AI_PROVIDER','ollama')
    analysis = {'probable_cause':'Possible bad XML','recommended_checks':['Validate XML'],'potential_impact':'Transformation failed','uncertainty':'Needs verification'}
    def fake(url, **kwargs):
        assert url=='http://127.0.0.1:11434/api/chat'
        assert 'demo' not in kwargs['json']['messages'][1]['content']
        return httpx.Response(200,request=httpx.Request('POST',url),json={'message':{'content':json.dumps(analysis)}})
    monkeypatch.setattr(ai.httpx,'post',fake)
    result=client.post('/v1/transactions/demo/analyze',headers=AUTH)
    assert result.status_code==200 and result.json()['analysis']==analysis

def test_review_rejects_success():
    audit.record('ok','sap','transformed',200,None,5)
    assert client.post('/v1/transactions/ok/review',headers=AUTH,json={'decision':'reviewed'}).status_code==409
    assert client.post('/v1/transactions/missing/review',headers=AUTH,json={'decision':'reviewed'}).status_code==404
