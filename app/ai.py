"""Optional, read-only LLM analysis of allowlisted fictional failure metadata."""
import json
import os
import httpx
from app import knowledge
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MODEL = 'gpt-4.1-mini'


class AnalysisUnavailable(Exception):
    pass


class Analysis(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    probable_cause: str = Field(min_length=1, max_length=1500)
    recommended_checks: list[str] = Field(min_length=1, max_length=5)
    potential_impact: str = Field(min_length=1, max_length=1500)
    uncertainty: str = Field(min_length=1, max_length=1500)


SCHEMA = {'type': 'object', 'additionalProperties': False,
          'properties': {'probable_cause': {'type': 'string'},
                         'recommended_checks': {'type': 'array', 'items': {'type': 'string'}},
                         'potential_impact': {'type': 'string'}, 'uncertainty': {'type': 'string'}},
          'required': ['probable_cause', 'recommended_checks', 'potential_impact', 'uncertainty']}
INSTRUCTIONS = ('You are an ERP incident triage assistant for a fictional local invoice transformation demo. '
                'Use only the supplied metadata. State plausible causes, not confirmed root causes. '
                'VALIDATION_OR_MAPPING is a broad category: malformed XML, source root mismatch, mapping failure '
                'or invalid/missing fields are possibilities; you cannot distinguish these from metadata alone. '
                'No invoice payloads, downstream delivery evidence or business context are available. '
                'Recommend read-only diagnostic checks, do not execute or recommend automatic changes/replays. '
                'State missing evidence and conditional impact clearly. Be concise.')


def analyze(row):
    # No payload, identifiers, timestamps, arbitrary error strings or local credentials leave the app.
    metadata = {'source': row['source'] if row['source'] in {'sap', 'infor'} else 'unknown',
                'http_status': row['http_status'] if row['http_status'] in {413, 415, 422} else 0,
                'error_category': row['error_code'] if row['error_code'] in {'CONTENT_TYPE', 'PAYLOAD_TOO_LARGE', 'VALIDATION_OR_MAPPING'} else 'OTHER'}
    provider = os.getenv('ERP_AI_PROVIDER', 'offline').strip().lower()
    guide = knowledge.lookup(metadata['error_category'])
    if provider == 'offline':
        return {'provider': 'offline', 'model': 'rule-based', 'analysis': {k:v for k,v in guide.items() if k != 'reference'},
                'knowledge_reference': guide['reference'], 'notice': 'Deterministic playbook lookup; no LLM was called.'}
    if provider == 'ollama':
        model = os.getenv('ERP_AI_MODEL', 'qwen2.5:3b').strip() or 'qwen2.5:3b'
        try:
            response = httpx.post('http://127.0.0.1:11434/api/chat', json={
                'model': model, 'stream': False, 'format': SCHEMA,
                'messages': [{'role':'system', 'content': INSTRUCTIONS}, {'role':'user', 'content':json.dumps({'metadata':metadata, 'playbook':guide})}],
                'options': {'temperature': 0, 'num_predict': 1000}}, timeout=120.0, follow_redirects=False)
            response.raise_for_status()
            result = Analysis.model_validate_json(response.json()['message']['content'])
            if any(not x.strip() or len(x)>1000 for x in result.recommended_checks):
                raise ValueError('invalid checks')
        except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
            raise AnalysisUnavailable('Local model unavailable. Start Ollama and install the configured model.') from None
        return {'provider':'ollama', 'model':model, 'analysis':result.model_dump(), 'knowledge_reference':guide['reference'],
                'notice':'Local LLM suggestion based on metadata and playbook; human verification required.'}
    if provider != 'openai':
        raise AnalysisUnavailable('Unsupported ERP_AI_PROVIDER; use offline, ollama or openai.')
    key = os.getenv('OPENAI_API_KEY', '').strip()
    if not key:
        raise AnalysisUnavailable('AI is not configured. Set OPENAI_API_KEY on the server.')
    model = os.getenv('ERP_AI_MODEL', MODEL).strip() or MODEL
    body = {'model': model, 'instructions': INSTRUCTIONS, 'input': json.dumps(metadata),
            'store': False, 'max_output_tokens': 1200,
            'text': {'format': {'type': 'json_schema', 'name': 'incident_analysis', 'strict': True, 'schema': SCHEMA}}}
    try:
        response = httpx.post('https://api.openai.com/v1/responses', json=body,
                              headers={'Authorization': 'Bearer ' + key}, timeout=40.0)
        response.raise_for_status()
        data = response.json()
        if data.get('status') != 'completed':
            raise ValueError('incomplete response')
        texts = [part['text'] for item in data.get('output', []) if item.get('type') == 'message'
                 for part in item.get('content', []) if part.get('type') == 'output_text']
        result = Analysis.model_validate_json(''.join(texts))
        if any(not s.strip() or len(s) > 1000 for s in result.recommended_checks):
            raise ValueError('invalid checks')
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError, ValidationError):
        raise AnalysisUnavailable('AI analysis unavailable. Check API credentials, model access, billing or connectivity.') from None
    return {'provider': 'openai', 'model': model, 'analysis': result.model_dump(),
            'notice': 'AI suggestion based on limited metadata; human verification required.'}
