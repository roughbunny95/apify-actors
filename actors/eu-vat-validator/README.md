# EU VAT Number Validator (VIES): Bulk Check

Validate **EU VAT numbers in bulk** with **VIES**, the European Commission's official service. For each number: **valid or not**, the **registered company name and address** (where the country shares them) and, if you add your own VAT number, the **official VIES consultation number** you can keep as proof of the check.

## Why use it

- **Zero-rated intra-EU invoices (reverse charge)** need a valid customer VAT number at the time of supply. The consultation number is the proof tax auditors ask for.
- **Clean B2B customer and supplier lists** in your ERP before invoicing.
- **Onboarding and KYB**: confirm that a company exists and is VAT-registered.
- **Automations and AI agents**: one call checks hundreds of numbers.

## Built for VIES's bad days

VIES depends on 27 national systems that are often busy or offline. This Actor:

- **Catches typos before asking VIES**: format checks for every EU country (plus the Italian check digit), so obvious mistakes come back instantly as `invalid_format` and are **free**.
- **Retries busy countries** with growing, randomised pauses, one request at a time per country (`MS_UNAVAILABLE`, `MS_MAX_CONCURRENT_REQ`...).
- **Stops launching new checks when VIES as a whole is overloaded** (`GLOBAL_MAX_CONCURRENT_REQ`), instead of hammering it.
- **Per-country report**: the run summary (OUTPUT) breaks results down by member state, with the VIES error codes seen, so you can tell a VIES-wide outage from one national registry having a bad day.
- **Never charges a non-answer**: if a country stays offline, the row says `unavailable`, try again later.
- Accepts messy input: spaces, dots, `GR` for Greece (converted to `EL`), a default country for numbers without prefix.

## Output example (illustrative values)

```json
{
  "input": "IT 12345678903",
  "fullVatNumber": "IT12345678903",
  "status": "valid",
  "valid": true,
  "name": "EXAMPLE S.P.A.",
  "address": "VIA EXAMPLE 1, 20100 MILANO MI",
  "requestDate": "2026-12-08",
  "consultationNumber": "WAPIAAAAZ1x2y3"
}
```

`status` is one of `valid`, `invalid`, `invalid_format`, `unavailable`.

## Pricing

**$3 per 1,000 VAT numbers answered by VIES** (valid or invalid). Wrong formats, duplicates and numbers VIES could not answer are **free**.

## Good to know

- Some countries (e.g. Germany, Spain) do not share name and address through VIES; you still get valid/invalid.
- The consultation number is issued only when you provide your own valid EU VAT number in "Your VAT number".
- This is a technical check against the official register, not tax advice.
