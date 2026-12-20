from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
SAMPLES = Path(__file__).resolve().parents[1] / "samples"
HEADERS = {"Content-Type": "application/xml", "X-API-Key": "test-only-not-a-real-key-12345"}


def submit(source, content):
    return client.post(f"/v1/invoices/{source}", content=content, headers=HEADERS)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_both_sources_map_to_same_invoice():
    results = [submit(s, (SAMPLES / f"{s}-invoice.xml").read_bytes()) for s in ("sap", "infor")]
    assert all(r.status_code == 200 for r in results)
    assert results[0].json()["invoice"] == results[1].json()["invoice"] == {
        "invoice_id": "DEMO-1001", "customer_id": "CUST-001", "currency": "SGD", "amount": "1250.50"}
    assert results[0].json()["correlation_id"] != results[1].json()["correlation_id"]


def test_malformed_xml():
    assert submit("sap", b"<broken>").status_code == 422


def test_missing_fields():
    assert submit("sap", b"<SAPInvoice/>").status_code == 422


def test_invalid_amount():
    payload = (SAMPLES / "sap-invoice.xml").read_bytes().replace(b"1250.50", b"NaN")
    assert submit("sap", payload).status_code == 422


def test_doctype_rejected():
    assert submit("sap", b'<!DOCTYPE SAPInvoice [<!ENTITY x SYSTEM "file:///etc/passwd">]><SAPInvoice>&x;</SAPInvoice>').status_code == 422


def test_unknown_source():
    assert submit("other", b"<SAPInvoice/>").status_code == 422


def test_mismatched_source():
    assert submit("infor", (SAMPLES / "sap-invoice.xml").read_bytes()).status_code == 422


def test_wrong_content_type():
    assert client.post("/v1/invoices/sap", json={}, headers={"X-API-Key": HEADERS["X-API-Key"]}).status_code == 415


def test_oversize_payload():
    assert submit("sap", b"x" * 256001).status_code == 413
