# Enterprise ERP Integration Framework

**Independent portfolio project | Release 0.1.0 | Proof of concept**

A vendor-neutral demonstration of how different ERP invoice formats can be transformed into a shared canonical model. It illustrates enterprise integration design, separation of source-specific mapping from API processing, validation and operational traceability.

## Business scenario

An organization operates multiple ERP platforms and needs a consistent invoice representation for downstream applications. Instead of building separate downstream logic for each source, a canonical integration layer translates incoming messages into a common contract.

## Architecture

```mermaid
flowchart LR
    S[Simulated SAP XML] --> A[REST API]
    I[Simulated Infor XML] --> A
    A --> M[Source-specific XSLT]
    M --> V[Canonical validation]
    V --> J[JSON response]
    A -.-> L[Correlation ID and logs]
    V -.-> E[Structured error response]
```

## Implemented capabilities

- REST endpoints for two fictional ERP invoice formats.
- Source-specific XSLT 1.0 mappings into a canonical XML structure, then JSON.
- Required-field, currency-format and amount validation.
- XML parser restrictions, payload size limit and restricted XSLT file/network access.
- Correlation identifiers and application logs without invoice payloads.
- Automated tests for success paths, malformed messages and selected security controls.

## Run locally (Python 3.11+)

In Windows PowerShell, from the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for interactive API documentation. In a second PowerShell window, from the same directory:

```powershell
curl.exe -X POST http://127.0.0.1:8000/v1/invoices/sap -H "Content-Type: application/xml" --data-binary "@samples/sap-invoice.xml"
curl.exe -X POST http://127.0.0.1:8000/v1/invoices/infor -H "Content-Type: application/xml" --data-binary "@samples/infor-invoice.xml"
```

Both messages produce the same canonical invoice (with distinct correlation IDs):

```json
{
  "invoice_id": "DEMO-1001",
  "customer_id": "CUST-001",
  "currency": "SGD",
  "amount": "1250.50"
}
```

The amount is represented as a decimal string to avoid floating-point rounding. The demo checks currency format only, not an ISO 4217 currency registry.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Repository structure

```text
app/          FastAPI and canonical transformation logic
mappings/     Source-specific XSLT files
samples/      Fictional XML invoices
tests/        Automated integration tests
```

## Limitations and roadmap

This is a local proof of concept, not a production-ready integration service. It does not connect to real SAP or Infor systems. It does not yet implement authentication, durable storage, idempotency, message queues, retries, delivery to a target system or centralized monitoring. A production design would also require contract/schema governance, authorization, observability, deployment controls and load/security testing.

All source formats and data are fictional; no proprietary company code, configurations or customer information are included. Review and understand the implementation before presenting it as part of your portfolio.
