"""Independent ERP invoice integration demonstration (not a production service)."""
import logging
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 256_000
log = logging.getLogger("uvicorn.error")
app = FastAPI(title="Enterprise ERP Integration Framework", version="0.1.0")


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


@app.post("/v1/invoices/{source}")
async def ingest_invoice(source: str, request: Request):
    correlation_id = str(uuid4())
    if request.headers.get("content-type", "").split(";")[0].strip().lower() not in {"application/xml", "text/xml"}:
        raise HTTPException(415, detail={"message": "Expected XML content type", "correlation_id": correlation_id})
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > MAX_BYTES:
            raise HTTPException(413, detail={"message": "Payload too large", "correlation_id": correlation_id})
        payload.extend(chunk)
    try:
        invoice = transform_invoice(bytes(payload), source)
    except (etree.XMLSyntaxError, etree.XSLTError, ValueError) as exc:
        log.warning("invoice_rejected correlation_id=%s", correlation_id)
        message = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, etree.LxmlError) else "Invalid XML or transformation failed"
        raise HTTPException(422, detail={"message": message, "correlation_id": correlation_id}) from exc
    log.info("invoice_transformed correlation_id=%s source=%s", correlation_id, source)
    return {"status": "transformed", "correlation_id": correlation_id, "source": source, "invoice": invoice}
