# Enterprise ERP Integration & Intelligent Operations Platform

**Version 1.0.0 | Independent portfolio demonstration | Local proof of concept**

A vendor-neutral integration and incident-triage reference implementation using fictional SAP and Infor invoice formats. The default workflow runs without paid API credits or an installed language model. Optional local or cloud LLMs provide read-only diagnostic suggestions.

## Business scenario

Multiple ERP sources feed a common invoice contract. Source-specific XSLT mappings isolate format differences; a canonical validation layer produces consistent JSON. Operational metadata provides traceability, while incident triage retrieves troubleshooting guidance and records human review decisions.

```mermaid
flowchart TD
  S[Simulated SAP XML] --> A[Authenticated REST API]
  I[Simulated Infor XML] --> A
  A --> M[XSLT mapping and validation]
  M --> J[Canonical JSON or structured error]
  M --> D[(SQLite transaction metadata)]
  D --> U[Operations dashboard]
  U --> K[Curated troubleshooting playbook]
  K --> O[Offline rule-based diagnosis]
  K --> L[Optional local Ollama LLM]
  U --> C[Optional OpenAI LLM]
  O --> H[Human review decision]
  L --> H
  C --> H
  H --> R[(Review history)]
```

## Quick start — Windows PowerShell

Python 3.11+ is required. From this project directory, run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:ERP_API_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$env:ERP_AI_PROVIDER = 'offline'
Set-Clipboard -Value $env:ERP_API_KEY
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/dashboard>. Paste the local key, click **Load / refresh**, then **Generate sample transactions**. On an empty database this creates two successful transformations and one intentional failure. Click **Analyze incident** against the failed row, review the rule-based guidance and select **Mark reviewed** or **Needs investigation**. The review is recorded in SQLite. It does not change the failed outcome or replay the message. Repeated sample generation adds new transactions.

Open <http://127.0.0.1:8000/docs> for API documentation. Stop the server with Ctrl+C. Environment variables are per terminal; regenerate or securely re-enter the key when restarting. Do not expose the app beyond loopback or publish keys.

## Capabilities

- Two source-specific XML/XSLT mappings into a shared canonical invoice format; decimal string amounts.
- Required-field, currency-format and amount validation; XML parser restrictions and XSLT access controls; request size limit.
- Local API-key authentication, correlation IDs, processing duration and SQLite transaction metadata; no invoice bodies retained.
- Dashboard metrics, latest 100 transactions, source/outcome filters, correlation ID search and one-click fictional examples.
- Default offline diagnosis from a curated category-based troubleshooting playbook, with reference identifiers and uncertainty statements. This is deterministic, not generative AI or vector RAG.
- Optional structured LLM analysis via Ollama or OpenAI. Only allowlisted failure metadata is provided to external AI; local Ollama also receives curated playbook guidance.
- Append-only incident review events in the application database, with latest decision visible in dashboard. Shared key does not identify individual reviewers.

## API overview

All endpoints except `/health`, documentation and the static dashboard require `X-API-Key`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Basic process response |
| POST | `/v1/invoices/{source}` | Transform fictional XML (`sap` or `infor`) |
| GET | `/v1/transactions` | Recent metadata |
| GET | `/v1/dashboard` | Summary and recent records |
| GET | `/v1/demo/samples` | Fictional test inputs |
| POST | `/v1/transactions/{correlation_id}/analyze` | Read-only incident guidance |
| POST | `/v1/transactions/{correlation_id}/review` | Record `reviewed` or `needs_investigation` |

## Optional local generative AI

Install Ollama on a permitted personal computer. Model size and speed depend on available memory. Example model: `qwen2.5:3b` (verify availability and model license before use). Run `ollama pull qwen2.5:3b`, ensure the local Ollama service is running, then set these variables in the server terminal before launching Uvicorn:

```powershell
$env:ERP_AI_PROVIDER = 'ollama'
$env:ERP_AI_MODEL = 'qwen2.5:3b'
```

The adapter calls only `http://127.0.0.1:11434/api/chat` and requests structured JSON. Local model availability and quality are not verified. No cloud API subscription is needed for this local option. To restore deterministic mode, set `ERP_AI_PROVIDER` to `offline` and restart the server.

## Optional OpenAI integration

Cloud API usage may incur charges; it is never needed for the default demo. Configure an available model and a private key in the server terminal before launching:

```powershell
$env:ERP_AI_PROVIDER = 'openai'
$env:ERP_AI_MODEL = 'gpt-4.1-mini' # example; use a model available to your API project
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'OpenAI API key' -AsSecureString)).Password
```

The Responses API receives only source category, HTTP status and error category, with structured output requested. No invoice payload, correlation ID, customer identifier or free-form logs are transmitted by this adapter. Verify provider terms and model access before use. Failed provider calls return an error, not a fabricated AI result. Offline mode remains available.

## Test suite and release validation

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

**34 automated tests passed in the development environment.** These cover transformations, authentication, security restrictions, audit storage, dashboard API, simulated input workflow, offline diagnosis, review status and mocked LLM calls. The local and cloud LLM adapters have not been tested against live models. Full browser interaction and installation on the portfolio owner's new laptop are pending. No production readiness claim is made.

## Repository layout

```text
app/          FastAPI, SQLite, dashboard, provider adapters, curated playbook
mappings/     Source-specific XSLT
samples/      Fictional invoice examples
tests/        Automated tests
README.md     Architecture and usage
CHANGELOG.md  Version history
```

`ERP_DB_PATH` may override the default `data/transactions.db`. Existing v0.3/v0.4 metadata databases can be backed up and reused locally; the review table is created on demand. Never upload local runtime data, credentials, `.venv` or caches.

## Scope and limitations

This is a completed **portfolio demo scope**, not a production ERP integration platform. No real SAP/Infor connectivity, downstream delivery, automatic replay, autonomous agent execution, vector database or RAG pipeline is included. Production deployment would require identity and role management, TLS, per-user auditability, durable delivery and idempotency, schema governance, retention controls, monitoring, load tests, security review and AI evaluation. Review status is a human decision record, not authorization to execute changes. Offline diagnosis is clearly differentiated from LLM output.

All examples are fictional and independently developed with AI-assisted coding for learning. No employer source code, configurations or customer information is included. Review the implementation before presenting it to recruiters. No software license has been selected yet; public visibility is not itself an open-source license.
