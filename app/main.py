"""Independent ERP invoice integration demonstration (not a production service)."""
import logging
import os
import secrets
import sqlite3
from time import perf_counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.security import APIKeyHeader
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from app import audit, ai
from typing import Literal
from pydantic import BaseModel
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 256_000
log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Enterprise ERP Integration Framework", version="1.0.0")


def safe_parser():
    return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)


def transform_invoice(payload: bytes, source: str):
    if source not in {"sap", "infor"}:
        raise ValueError("Unsupported source; use sap or infor")
    root = etree.fromstring(payload, parser=safe_parser())
    if root.getroottree().docinfo.doctype:
        raise ValueError("DOCTYPE is not permitted")
    expected = {"sap": "SAPInvoice", "infor": "InforInvoice"}[source]
    if root.tag != expected:
        raise ValueError("XML root does not match selected source")
    sheet = etree.parse(str(ROOT / "mappings" / f"{source}.xslt"), parser=safe_parser())
    transform = etree.XSLT(sheet, access_control=etree.XSLTAccessControl.DENY_ALL)
    canonical = transform(root).getroot()
    def required(name):
        text = (canonical.findtext(name) or "").strip()
        if not text:
            raise ValueError(f"Missing {name}")
        return text
    invoice_id = required("InvoiceId")
    customer_id = required("CustomerId")
    currency = required("Currency").upper()
    if len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise ValueError("Currency must be a three-letter code")
    try:
        amount = Decimal(required("Amount"))
        if not amount.is_finite() or amount < 0 or amount > Decimal("999999999999.99") or amount.as_tuple().exponent < -2:
            raise ValueError("Amount must be nonnegative and have at most two decimals")
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc
    return {"invoice_id": invoice_id, "customer_id": customer_id,
            "currency": currency, "amount": format(amount, ".2f")}


@app.get("/health")
def health():
    return {"status": "ok"}


api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: str | None = Depends(api_key_header)):
    expected = os.getenv("ERP_API_KEY")
    if not expected or len(expected) < 24:
        raise HTTPException(503, detail="API key configuration unavailable")
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(401, detail="Invalid or missing API key", headers={"WWW-Authenticate": "APIKey"})


@app.get("/v1/transactions", dependencies=[Depends(require_api_key)])
def transactions(limit: int = Query(20, ge=1, le=100)):
    try:
        return {"transactions": audit.recent(limit)}
    except (sqlite3.Error, OSError):
        log.error("transaction_store_unavailable")
        raise HTTPException(503, detail="Transaction store unavailable")


@app.post("/v1/invoices/{source}", dependencies=[Depends(require_api_key)])
async def ingest_invoice(source: str, request: Request):
    correlation_id = str(uuid4())
    started = perf_counter()
    safe_source = source if source in {"sap", "infor"} else "unknown"

    async def save(status, http_status, error_code=None):
        try:
            await run_in_threadpool(audit.record, correlation_id, safe_source, status,
                                    http_status, error_code, round((perf_counter()-started)*1000))
        except (sqlite3.Error, OSError):
            log.error("transaction_store_unavailable correlation_id=%s", correlation_id)
            raise HTTPException(503, detail={"message": "Transaction store unavailable", "correlation_id": correlation_id})

    async def reject(http_status, error_code, message):
        await save("failed", http_status, error_code)
        log.warning("invoice_rejected correlation_id=%s error_code=%s", correlation_id, error_code)
        raise HTTPException(http_status, detail={"message": message, "correlation_id": correlation_id})

    if request.headers.get("content-type", "").split(";")[0].strip().lower() not in {"application/xml", "text/xml"}:
        await reject(415, "CONTENT_TYPE", "Expected XML content type")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > MAX_BYTES:
            await reject(413, "PAYLOAD_TOO_LARGE", "Payload too large")
        payload.extend(chunk)
    try:
        invoice = await run_in_threadpool(transform_invoice, bytes(payload), source)
    except (etree.XMLSyntaxError, etree.XSLTError, ValueError) as exc:
        message = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, etree.LxmlError) else "Invalid XML or transformation failed"
        await reject(422, "VALIDATION_OR_MAPPING", message)
    await save("transformed", 200)
    log.info("invoice_transformed correlation_id=%s source=%s", correlation_id, safe_source)
    return {"status": "transformed", "correlation_id": correlation_id, "source": source, "invoice": invoice}


@app.get("/dashboard", include_in_schema=False)
def dashboard():
    # Only the static UI is public; data requests require the same API key.
    return FileResponse(ROOT / "app" / "dashboard.html", media_type="text/html", headers={
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'",
    })


@app.get("/v1/dashboard", dependencies=[Depends(require_api_key)])
def dashboard_data(response: Response, limit: int = Query(100, ge=1, le=100)):
    response.headers["Cache-Control"] = "no-store"
    try:
        return audit.dashboard_snapshot(limit)
    except (sqlite3.Error, OSError):
        log.error("transaction_store_unavailable")
        raise HTTPException(503, detail="Transaction store unavailable")


@app.post('/v1/transactions/{correlation_id}/analyze', dependencies=[Depends(require_api_key)])
def analyze_failure(correlation_id: str, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    try:
        row = audit.lookup(correlation_id)
    except (sqlite3.Error, OSError):
        raise HTTPException(503, detail='Transaction store unavailable') from None
    if row is None:
        raise HTTPException(404, detail='Transaction not found')
    if row['status'] != 'failed':
        raise HTTPException(409, detail='Only failed transactions can be analyzed')
    try:
        return ai.analyze(row)
    except ai.AnalysisUnavailable as exc:
        raise HTTPException(503, detail=str(exc)) from None


@app.get('/v1/demo/samples', dependencies=[Depends(require_api_key)])
def demo_samples(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'samples': [{'source': source, 'xml': (ROOT / 'samples' / f'{source}-invoice.xml').read_text(encoding='utf-8')} for source in ('sap', 'infor')] + [{'source':'sap', 'xml':'<broken>'}]}


class Review(BaseModel):
    decision: Literal['reviewed', 'needs_investigation']


@app.post('/v1/transactions/{correlation_id}/review', dependencies=[Depends(require_api_key)])
def review_failure(correlation_id: str, review: Review, response: Response):
    response.headers['Cache-Control'] = 'no-store'
    try:
        outcome = audit.add_review(correlation_id, review.decision)
    except (sqlite3.Error, OSError):
        raise HTTPException(503, detail='Transaction store unavailable') from None
    if outcome == 'missing':
        raise HTTPException(404, detail='Transaction not found')
    if outcome == 'not_failed':
        raise HTTPException(409, detail='Only failed transactions can be reviewed')
    return {'status': 'recorded', 'decision': review.decision, 'notice': 'Review recorded; no invoice was modified or replayed.'}
