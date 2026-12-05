# Lisbon v4 independent accuracy review

**Awaiting independent review.** Record a decision against the exact bytes of [accuracy-v4.json](accuracy-v4.json), SHA-256 `1ac4835313aa1bc71e98c1bbfa500369bf9cf18963d2669ff68168e9d906add9`. The fixture covers 20 global and 29 regional queries. All 49 positive ID expectations across 43 queries matched source records. All six expected misses returned zero FTS hits in their pinned index. The tables pair each expectation with its source record and the observed rank in the [Valencia and Oriente rerun](v4-valencia-oriente-evaluation.json).

## Reviewer decisions

1. Review the queries against the source facts below before accepting the ranks. Confirm country aliases in the intended languages, including Portuguese França. The requested defaults for bare names are London, United Kingdom and Sydney, Australia. Verify that each ranks first and that the other exact-name cities in the table remain in the top ten. For Valencia, verify Spain ranks first and the city in Carabobo, Venezuela remains discoverable.

2. For Seixal, confirm that the city should be first and the neighbourhood should remain discoverable. For Rossio, confirm the intended target is Praça Dom Pedro IV at its polygon, displayed under its canonical name with an alias match. The source also contains a locality and transport features named Rossio. For Oriente, verify the first result is the mainline rail station. The pinned GeoPackage identifies point 6297158592 as “Lisboa - Oriente”, tagged `railway=station`, `public_transport=station` and `train=yes`. Its official name is “Estação Ferroviária de Lisboa - Oriente”. The bare query matches part of the indexed canonical name.
3. Check the landmark, boundary and address examples. Praia Grande represents the western part of the Lisbon extract. São Bento and Sao Bento should resolve to the same neighbourhood. Largo da Boa Hora 15 and Convento da Boa Hora are two different records derived from the same polygon. For the six expected misses, assess whether each query is useful for this edition given its coverage.
4. Record reviewer name, review date, fixture SHA-256, decision (approve or request changes), and any disputed query, expected ID, rank or rationale in the review record. If expectations change, rerun search against the revised fixture and review its new digest.

### Independent decision record

| Field | Reviewer entry |
|---|---|
| Reviewer and date | Pending |
| Reviewed fixture SHA-256 | Pending |
| Decision and rationale | Pending |
| Queries requiring a different ID, scope or rank | Pending |

## Source and rank checks

For each positive expectation, the cross-check looked up the expected stable ID in the Natural Earth DBF or the Lisbon GeoPackage. It compared source names and aliases after case and accent folding, and compared source street and house-number tags for addresses. Regional IDs below give the OSM object type and number. The fixture contains the full search IDs and the required type and match explanation where applicable. The global country keys are ADM0_A3 and the city keys are ne_id.

The last two values on positive rows are the required position and the observed position. Twenty queries require a specific first ID. Each negative was checked with FTS against its pinned index in addition to the source checks below. The empty-result expectations apply only to the recorded index and query. Source matches support identity and spelling. The reviewer decides whether a result answers the intended query.

### Global search

| Query | Source ID, source name or administrative context, required / observed rank |
|---|---|
| Portugal | PRT · Portugal (NAME) · top 10 / 1 |
| España | ESP · Spain (NAME_ES) · top 10 / 1 |
| Deutschland | DEU · Germany (NAME_DE) · top 10 / 1 |
| França | FRA · France (NAME_PT) · top 10 / 1 |
| 日本 | JPN · Japan (NAME_JA) · top 10 / 1 |
| Italia | ITA · Italy (NAME_ES) · top 10 / 1 |
| Nederland | NLD · Netherlands (NAME_NL) · top 10 / 1 |
| Lisbon | 1159151273 · Lisbon (Lisboa, Portugal) · top 10 / 1 |
| London | 1159151577 · London (Westminster, United Kingdom) · first / 1<br>1159125229 · London (Kentucky, United States of America) · top 10 / 2<br>1159131487 · London (Ontario, Canada) · top 10 / 3 |
| Madrid | 1159151503 · Madrid (Comunidad de Madrid, Spain) · top 10 / 1 |
| United States | USA · United States of America (NAME_LONG) · top 10 / 1 |
| Brazil | BRA · Brazil (NAME) · top 10 / 1 |
| India | IND · India (NAME) · top 10 / 1 |
| Sydney | 1159151623 · Sydney (New South Wales, Australia) · first / 1<br>1159150267 · Sydney (Nova Scotia, Canada) · top 10 / 2 |
| Valencia | 1159150791 · Valencia (Comunidad Valenciana, Spain) · first / 1<br>1159150507 · Valencia (Carabobo, Venezuela) · top 10 / 2 |
| Atlanta | 1159151489 · Atlanta (Georgia, United States of America) · top 10 / 1 |
| New York | 1159151575 · New York (New York, United States of America) · top 10 / 1 |
| Tokyo | 1159151609 · Tokyo (Tokyo, Japan) · top 10 / 1 |
| Atlantis | No matching source name in checked country or city fields · empty / 0 results |
| NoSuchPlace12345 | No matching source name in checked country or city fields · empty / 0 results |

### Lisbon regional search

| Query | OSM ID, source class or address, required / observed rank |
|---|---|
| Lisboa | node 265958490 · city · first / 1 |
| Cascais | node 25611736 · town · first / 1 |
| Sintra | node 25611733 · town · first / 1 |
| Rossio | way 1317749306 · Praça Dom Pedro IV, attraction, alt_name Rossio · first / 1 |
| Belém | node 206169708 · village · first / 1 |
| Praça do Comércio | way 677181958 · attraction · first / 1 |
| São Bento | node 1148841800 · neighbourhood · first / 1 |
| Oriente | node 6297158592 · Lisboa - Oriente, railway station · first / 1<br>node 11515047634 · stop_position · top 10 / 2 |
| Mosteiro dos Jerónimos | relation 11318514 · museum · first / 1 |
| Rua do Comércio 75 | node 33360497 · Rua do Comércio 75 · top 10 / 1 |
| Rua Professor João Barreira 1A | node 262369214 · Rua Professor João Barreira 1A · top 10 / 1 |
| Avenida da Liberdade 10 | node 12386894081 · Avenida da Liberdade 10 · top 10 / 1 |
| Rua Augusta 100 | node 5294867169 · Rua Augusta 100 · top 10 / 1 |
| Rua Augusta 1 | No matching street/number pair in source address tags checked · empty / 0 results |
| Rua da Prata 50 | No matching street/number pair in source address tags checked · empty / 0 results |
| Almada | node 25619073 · city · first / 1 |
| Oeiras | node 891706103 · town · first / 1 |
| Estoril | node 671839588 · village · first / 1 |
| Setúbal | node 25254931 · city · first / 1 |
| NoSuchAddress12345 | Synthetic name absent from source names and tags checked · empty / 0 results |
| Sao Bento | node 1148841800 · neighbourhood · first / 1 |
| Barreiro | node 25619069 · city · first / 1 |
| Seixal | node 25619071 · city · first / 1<br>node 1113256115 · neighbourhood · top 10 / 2 |
| Rua Augusta 10 | No matching street/number pair in source address tags checked · empty / 0 results |
| Praia Grande | node 13039348810 · village · first / 1 |
| Largo da Boa Hora 15 | relation 1384328 · Largo da Boa Hora 15 · top 10 / 1 |
| Convento da Boa Hora | relation 1384328 · place_of_worship · top 10 / 1 |
| MUDE - Museu do Design | relation 1396217 · museum · top 10 / 1 |
| LoureShopping | relation 2915561 · mall · top 10 / 1 |

## Verified local inputs

| File | SHA-256 |
|---|---|
| Natural Earth country ZIP | `ce1ac7036499a0edd641fbc093cd209a98f96a49d2eca8480aaacad35138a7f6` |
| Natural Earth populated places ZIP | `2963ee08f7743f13f37d5243acd77a2f7a510e26a36c7e04b920f1b381f2b251` |
| M4 Lisbon GeoPackage | `c1693667dda29acc04f8ccfeb9b26090dc06c282889fd522f0d2e30f7ae97fd6` |
| Global search SQLite | `6473ca87b15703f84830337bfc560b3460e55817cf17ce77e10492bb875d2db2` |
| Lisbon v4 search SQLite | `bef0780dad31ad3ed04f5fc6e9932d60632633d04262d6278b3495e1a43b21ca` |

The [global manifest](../../../../config/map-gazetteer.json) and [Lisbon catalog](../../../../config/map-places.json) identify source versions, URLs and licenses. Natural Earth provides public-domain data. The Lisbon data is attributed to OpenStreetMap contributors under ODbL 1.0.
