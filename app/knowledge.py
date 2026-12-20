"""Curated troubleshooting playbook; deterministic lookup, not an LLM or vector RAG."""
PLAYBOOK = {
    'CONTENT_TYPE': ('KB-001', 'The submitted content type is not XML.', ['Check the Content-Type header for application/xml or text/xml.', 'Verify the sender serializes an XML body.']),
    'PAYLOAD_TOO_LARGE': ('KB-002', 'The payload exceeded the configured 256,000-byte limit.', ['Check payload byte length and sender batching.', 'Review the integration contract before proposing a limit change.']),
    'VALIDATION_OR_MAPPING': ('KB-003', 'Possible malformed XML, mismatched source root, XSLT failure or invalid mandatory fields.', ['Validate XML syntax and the source-specific root element.', 'Check invoice ID, customer ID, currency and amount.', 'Review the matching XSLT and reproduce with fictional data.']),
    'OTHER': ('KB-004', 'Available metadata is insufficient to identify a probable cause.', ['Locate the correlation ID in application logs.', 'Review the source integration contract and reproduce safely.']),
}

def lookup(category):
    ref, cause, checks = PLAYBOOK.get(category, PLAYBOOK['OTHER'])
    return {'reference': ref, 'probable_cause': cause, 'recommended_checks': checks,
            'potential_impact': 'This invoice transformation failed; downstream impact is not established.',
            'uncertainty': 'Rule-based guidance only. Confirm with authorized source evidence before taking action.'}
