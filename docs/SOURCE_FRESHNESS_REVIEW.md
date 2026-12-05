# Medical and travel source review

Reviewed 2026-11-11 (America/New_York). This is a source-page and metadata
review, not a claim that every stored file or contact detail was revalidated.
The CLI remains fully offline; it does not refresh records in the background.

## Medical and emergency-preparedness files

| Manifest source | Evidence checked | Result and remaining limit |
| --- | --- | --- |
| `who-basic-emergency-care` | The [WHO publication page](https://www.who.int/publications/i/item/9789241513081) dates the title 30 October 2018. Text extracted from the [configured PDF URL](https://hlh.who.int/docs/librariesprovider4/clinical-care/who-icrc-basic-emergency-care.pdf) identifies a 240-page participant workbook, shows the matching WHO ISBN 978-92-4-151308-1, and states CC BY-NC-SA 3.0 IGO on its copyright page. | The observed online metadata is consistent with the manifest's 2018 version and license. WHO's publication page also lists newer course materials; the 2018 workbook is a dated reference, not a current-care guarantee. No publisher checksum or local byte-to-source comparison was obtained, so the installed file remains unverified and `verified_at` remains unset. |
| `fema-emergency-supply-list` | The configured [Ready.gov PDF](https://www.ready.gov/sites/default/files/2021-02/ready_checklist.pdf) could not be fetched for direct inspection in this review. A different [Ready.gov checklist](https://www.ready.gov/sites/default/files/2024-05/ready_supply-kit-checklist.pdf) appears in official search results. | The selected URL's `2021-02` path is not a verified publication date. Exact edition, currentness, and reuse terms remain unconfirmed. The manifest keeps the existing URL and adds a visible warning; changing the source requires an exact-file and rights review. |

The WHO PDF rights statement covers noncommercial sharing with attribution and
share-alike conditions. It cautions that third-party material may need separate
permission. This review does not add either PDF, or a derived copy, to Git.

## Travel contacts

The existing six records point to official pages. This spot check confirmed
the listed main contact details on the linked pages without changing their
recorded verification timestamps:

| Record | Official page checked | Match observed |
| --- | --- | --- |
| Atlanta city information | [Atlanta city directory](https://www.atlantaga.gov/residents/city-directory) | ATL311 outside-city number 404-546-0311. |
| New York City information | [NYC government contact page](https://www.nyc.gov/main/your-government/contact-nyc-government?locale=en) | 911 is for emergencies; 212-639-9675 reaches non-emergency 311 from outside the city. |
| U.S. Embassy London | [UK travel advisory](https://travel.state.gov/en/international-travel/travel-advisories/united-kingdom.html) | Nine Elms address and +44-20-7499-9000 switchboard. |
| U.S. Consular Agency Valencia | [Spain judicial assistance page](https://travel.state.gov/content/travel/en/legal/Judicial-Assistance-Country-Information/Spain.html) | Doctor Romagosa address and +34-96-351-6973. |
| U.S. Embassy Lisbon | [Portugal travel advisory](https://travel.state.gov/en/international-travel/travel-advisories/portugal.html) | Sete-Rios address and +351-21-770-2122 main number. |
| U.S. Embassy Madrid | [Spain travel advisory](https://travel.state.gov/en/international-travel/travel-advisories/spain.html) | Calle Serrano address and +34-91-123-8866 main number. |

These pages can change after this review. The existing `verified_at` values
describe the earlier full-record review; this spot check does not verify every
field, emergency short code, or after-hours service. Confirm official local
guidance immediately before travel. City 311 lines are not emergency lines.

## Enforced freshness rules

- Travel timestamps require an explicit timezone. A record is returned only
  from its `verified_at` instant until, but not including, `valid_until`.
  Future-dated verification and expired records fail closed.
- A travel record cannot claim a validity period longer than 90 days. This is
  an upper bound, not a promise that a phone number remains correct for 90 days.
- If both manifest `published_at` and `verified_at` exist, publication cannot
  be later than verification. Index time remains separate from source time.

The manifest does not acquire a `verified_at` value merely because a web page
was viewed or the local file was indexed. To set one, fetch the exact selected
file, inspect its rights and edition, record its local SHA-256 and any publisher
checksum or signature, and document the comparison. Travel records need the
same field-by-field official-source review before extending their validity.
