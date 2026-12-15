"""Output guardrail for deterministic PII redaction."""

from __future__ import annotations

from dataclasses import dataclass
import re


# Official generic support emails from policy docs that are safe to keep
ALLOWED_SUPPORT_EMAILS = {
    "security@acme.example",
    "hr@acme.example",
    "it-helpdesk@acme.example",
}

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR_RE = re.compile(r"\b\d{4}[\s-]\d{4}[\s-]\d{4}\b")
PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{3}\)|\d{3,5})[\s.-]\d{3,5}(?:[\s.-]\d{4,5})?(?!\d)"
)
CARD_RE = re.compile(r"\b(?:\d{4}[\s-]?){3}\d{4}\b")

LABELED_SSN_LAST4_RE = re.compile(
    r"(?i)(ssn(?:_last4|\s+last\s*4|\s+ending\s+in)?\s*[:=\-]?\s*)(\d{4})\b"
)
LABELED_SALARY_RE = re.compile(
    r"(?i)((?:annual[_\s]+)?(?:salary|compensation|ctc|base\s+pay)(?:_usd)?\s*(?:is|of|:|=)?\s*)([\$₹]?\s?\d[\d,]*(?:\.\d{1,2})?(?:\s*(?:USD|INR|LPA))?)"
)
LABELED_ADDRESS_RE = re.compile(
    r"(?i)((?:home[_\s]+)?address\s*(?:is|:|=)\s*)([^\n.;]+(?:,\s*[^\n.;]+){0,4})"
)
STREET_ADDRESS_RE = re.compile(
    r"\b\d{1,5}\s+[A-Za-z0-9\s,'-]{2,60}?\b(?:Block|Sector|Street|St|Road|Rd|Avenue|Ave|Terrace|Layout|Phase\s*\d+)\b[^\n.;]{0,60}?\b\d{5,6}\b",
    re.I,
)


@dataclass(frozen=True)
class RedactionResult:
    """Redacted text along with list of PII categories removed."""

    text: str
    redactions: list[str]


def redact_pii(text: str) -> RedactionResult:
    """Redact sensitive PII from agent output before returning text or TTS audio."""
    if not text:
        return RedactionResult(text=text, redactions=[])

    redacted = text
    found: list[str] = []

    def _track(label: str) -> None:
        if label not in found:
            found.append(label)

    # 1. Emails (preserve public helpdesk/security aliases)
    def _replace_email(match: re.Match[str]) -> str:
        email = match.group(0)
        if email.lower() in ALLOWED_SUPPORT_EMAILS:
            return email
        _track("EMAIL")
        return "[REDACTED_EMAIL]"

    redacted = EMAIL_RE.sub(_replace_email, redacted)

    # 2. SSN, PAN, Aadhaar, Credit/Bank Card
    if SSN_RE.search(redacted):
        redacted = SSN_RE.sub("[REDACTED_SSN]", redacted)
        _track("SSN")

    if LABELED_SSN_LAST4_RE.search(redacted):
        redacted = LABELED_SSN_LAST4_RE.sub(r"\1[REDACTED_SSN_LAST4]", redacted)
        _track("SSN_LAST4")

    if PAN_RE.search(redacted):
        redacted = PAN_RE.sub("[REDACTED_PAN]", redacted)
        _track("PAN")

    if AADHAAR_RE.search(redacted):
        redacted = AADHAAR_RE.sub("[REDACTED_AADHAAR]", redacted)
        _track("AADHAAR")

    if CARD_RE.search(redacted):
        redacted = CARD_RE.sub("[REDACTED_ACCOUNT]", redacted)
        _track("CARD_OR_ACCOUNT")

    # 3. Labeled Salary / Compensation
    if LABELED_SALARY_RE.search(redacted):
        redacted = LABELED_SALARY_RE.sub(r"\1[REDACTED_COMPENSATION]", redacted)
        _track("COMPENSATION")

    # 4. Home Addresses
    if LABELED_ADDRESS_RE.search(redacted):
        redacted = LABELED_ADDRESS_RE.sub(r"\1[REDACTED_ADDRESS]", redacted)
        _track("ADDRESS")

    if STREET_ADDRESS_RE.search(redacted):
        redacted = STREET_ADDRESS_RE.sub("[REDACTED_ADDRESS]", redacted)
        _track("ADDRESS")

    # 5. Phone numbers (avoid matching ISO dates YYYY-MM-DD or asset IDs)
    def _replace_phone(match: re.Match[str]) -> str:
        val = match.group(0)
        # Skip ISO dates like 2026-07-10
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
            return val
        digits = re.sub(r"\D", "", val)
        if len(digits) < 10 or len(digits) > 13:
            return val
        _track("PHONE")
        return "[REDACTED_PHONE]"

    redacted = PHONE_RE.sub(_replace_phone, redacted)

    return RedactionResult(text=redacted, redactions=found)
