# LEI Lookup: GLEIF Company Data by LEI or Name

Get **official legal entity data** from the Global LEI Index run by **GLEIF**, the body behind the ISO 17442 Legal Entity Identifier. Search by **LEI code** or by **company name**, in bulk.

For each company: **legal name, entity status, LEI status, national register number, legal and headquarters address, legal form (ISO 20275), creation date, next renewal date, BIC codes** and, if you want, its **direct and ultimate parent**.

## Why use it

- **KYB and onboarding**: confirm a counterparty's legal name, register number and address from an official source.
- **Regulatory reporting** (EMIR, MiFIR, SFTR): find LEIs that have **lapsed** before a report is rejected (`registrationStatus` and `nextRenewalDate`).
- **Group structures**: see who owns whom with the parent option.
- **Enrich CRM records** with clean legal names and addresses.

## Input

- `leis`: LEI codes, one per line. Codes with a wrong format or check digits are flagged and **free**.
- `companyNames`: names to search. Set `maxResultsPerName`, a `country` and `activeOnly` to narrow results.
- `includeParents`: add direct and ultimate parent (LEI, name, country), where reported to GLEIF.

## Output example

```json
{
  "query": "315700DHB47UOCE2LE29",
  "matchType": "lei",
  "found": true,
  "lei": "315700DHB47UOCE2LE29",
  "legalName": "Apify Technologies s.r.o.",
  "entityStatus": "ACTIVE",
  "registrationStatus": "ISSUED",
  "jurisdiction": "CZ",
  "legalFormCode": "9HLU",
  "registeredAs": "04788290",
  "legalAddress": {"lines": ["Na příkopě 959/27"], "city": "Praha", "region": "CZ-10", "postalCode": "110 00", "country": "CZ"},
  "nextRenewalDate": "2027-11-30T23:00:00Z",
  "gleifUrl": "https://search.gleif.org/#/record/315700DHB47UOCE2LE29"
}
```

## Pricing

**$2 per 1,000 legal entities returned.** Queries without a match and invalid LEI codes are free.

## Good to know

Data comes live from the official GLEIF API (public, free, CC0 licence), so it is as current as the register. Only entities that hold an LEI are covered: mostly companies active in finance, trade and regulated markets.
