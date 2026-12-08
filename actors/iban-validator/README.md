# IBAN Validator: Bank Name, BIC & SEPA Check

Check thousands of IBANs in one run. For each one you get **valid or not, and why**, plus the **bank name, BIC/SWIFT, bank and branch code, SEPA zone** and whether the bank has **merged** into another one.

Everything runs **offline inside the Actor**: IBANs are never sent to a third-party service.

## Why use it

- **Clean customer and supplier master data** before a SEPA payment run or a direct-debit batch: a wrong IBAN means a rejected payment and a fee.
- **Fill in missing BICs** in ERP or accounting exports.
- **Spot outdated bank details**: banks that merged keep working for a while, then stop.
- **Validate form inputs** from an automation (Make, n8n, Zapier) or an AI agent.

## What it checks

1. Characters and length for the country (80+ countries)
2. IBAN check digits (catches almost every typo)
3. National check digits where the country has them (e.g. Italy's CIN, Spain, France, Belgium)
4. Bank code against the national bank registries, to return bank name and BIC

## Output example

```json
{
  "input": "IT60 X054 2811 1010 0000 0123 456",
  "iban": "IT60X0542811101000000123456",
  "valid": true,
  "error": null,
  "countryCode": "IT",
  "bankCode": "05428",
  "branchCode": "11101",
  "bic": "BCITITMM",
  "bankName": "INTESA SANPAOLO S.P.A.",
  "bankStatus": "merged",
  "successorBankCode": "03111",
  "inSepaZone": true,
  "formatted": "IT60 X054 2811 1010 0000 0123 456"
}
```

Invalid IBANs come back with a plain-English reason, e.g. `"Wrong check digits (typo or invented IBAN)"`.

## Pricing

**$0.50 per 1,000 IBANs checked.** Empty lines and duplicates are free. Use "Return only valid IBANs" to skip invalid ones; skipped rows are not charged.

## Good to know

- A valid IBAN means it is correctly built and the bank exists; it does not prove that the account is open or who owns it.
- Bank names and BICs come from public national bank registries bundled in the Actor and are updated with each release.
