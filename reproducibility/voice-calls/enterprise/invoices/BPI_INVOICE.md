# Invoice linkage in a real enterprise event log

## Source and scope

B. F. van Dongen, [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), 4TU.Centre for Research Data, 2019. The [organizers' description](https://icpmconference.org/2019/icpm-2019/contests-challenges/bpi-challenge-2019/) describes the CSV, the multinational coatings business, the anonymized fields and automated batch users. The [process owner's second question](https://www.tf-pm.org/competitions-awards/bpi-challenge/2019) asks how to relate goods receipt, invoice receipt and clearing events when several occur on one purchase item.

The script reads the [pinned CSV mirror](https://github.com/mrsonuk/BPI_Challenge_2019/blob/7e88affd1584a33ad1a6df73113df6a2633b017e/Dataset/BPIChallenge2019_Original.zip). It verifies both byte digests and the organizer's published counts of 1,595,923 events, 251,734 purchase items, 76,349 purchase orders and 42 activities. The ZIP is 36,720,297 bytes, the inner CSV is 527,457,189 bytes. Neither is redistributed here.

| File | SHA-256 |
|---|---|
| BPIChallenge2019_Original.zip | 372b5a15c30f4a21b370db25b1912cc60ad1104d4198cfd34f8aecb2f4c2425a |
| BPI_Challenge_2019.csv | 7d592fb425690d13011d1b874fe2af63f61a66acfc368ecf87b4ed266e6cdb00 |

## Reproduce

Use Python 3.10 or later with assertions enabled. The script uses the standard library, prints only aggregate results and removes the temporary ZIP after a network run. For local use replace --fetch with the path to the pinned ZIP.

~~~sh
python -B bpi_invoice.py --fetch > reproduced_bpi.json
python -c "import json; assert json.load(open('reproduced_bpi.json')) == json.load(open('bpi_invoice.json'))"
~~~

## Main linkage test

The published file identifies events and purchase order items. It contains no shared invoice ID that directly links each Record Invoice Receipt event with a Clear Invoice event inside a purchase item. This test uses the file as published. No links are removed or randomly reassigned. The original company might hold additional records.

| Sequential selection | Purchase items remaining |
|---|---:|
| All items in the source | 251,734 |
| Exclude cancellations of goods receipts or invoice receipts, subsequent invoices, their cancellations and vendor debit memos | 243,203 |
| Exactly two invoice receipts and two clearings | 1,353 |
| Same positive recorded value across the four events | 1,330 |
| At least one chronological one-to-one pairing | 1,330 |
| Four distinct calendar dates | 1,022 |

The final group spans 785 purchase orders. Restricting to separate dates avoids using timestamp ties to establish ambiguity. The anonymized cumulative net worth field is used only as a recorded-value filter. It cannot establish actual amounts paid, and the test does not add those values. A clearing is the event named Clear Invoice. We do not infer external payment dates, contractual deadlines, misconduct, or billing errors.

For each of the two possible one-to-one pairings, discard it if either clearing precedes its paired receipt. For each surviving pairing count the receipts whose clearing date falls within 30 calendar days of receipt, inclusive. The 30 days and half-of-receipts decision are illustrative analyst choices. No contract is observed. We assume no further restrictions across items. Every matching must satisfy these conditions for the results to apply.

Of 1,022 items, 603 allow both pairings. Only 173 can change the 30-day count. Each changes it by exactly one. The attainable total ranges from 972 to 1,145 of 2,044 receipts. Bitset enumeration verifies that every intervening integer is attainable. At each clearing, matching the oldest open receipt gives 1,010 within 30 days, while matching the newest open receipt gives 1,107. These rules answer the half-of-receipts question differently. Neither rule supplies independent evidence.

One authoritative link within an ambiguous item determines its two pairs. To certify every link, each of the 603 ambiguous items must be checked. For the exact 30-day count only the 173 count-changing items matter. Each is necessary because changing its pairing alone changes the total while preserving every other reply. One correct link per such item suffices. These are attainable minimum check counts under the stated constraints. No actual independent confirmations were collected.

For the weaker question of at least 1,022 qualifying receipts, 50 replies confirming each item's higher count raise the lower bound from 972 to 1,022. Alternatively, 124 lower replies reduce the upper bound from 1,145 to 1,021. Mixed replies can require up to 173 checks. These counts concern a conditional decision, not observed compliance.

## Sensitivity checks

| Cohort or cutoff | Items | All links | Count only | Attainable count | Oldest first | Newest first |
|---|---:|---:|---:|---:|---:|---:|
| 14 days | 1,022 | 603 | 176 | 287–463 | 290 | 460 |
| 30 days | 1,022 | 603 | 173 | 972–1,145 | 1,010 | 1,107 |
| 45 days | 1,022 | 603 | 227 | 1,254–1,481 | 1,391 | 1,344 |
| 60 days | 1,022 | 603 | 169 | 1,548–1,717 | 1,632 | 1,633 |
| 30 days, first eligible item by item ID in each order | 785 | 478 | 142 | 715–857 | 749 | 823 |
| 30 days, matching goods records | 792 | 494 | 142 | 711–853 | 742 | 822 |
| 30 days, both goods events before either invoice receipt | 324 | 171 | 47 | 382–429 | 395 | 416 |

The first goods check requires exactly two equally valued goods receipt records at the same recorded value, each no later than its corresponding chronological clearing. The stricter check requires both of these goods receipts on dates before the first invoice receipt. Both are cohort restrictions. The four-event invoice pairing rules are unchanged. A single purchase order may contain many items. Conditional identification bounds describe the selected logs and assume no shared pairing restrictions. They are not sampling intervals. The wider population may involve partial settlements, consolidated invoices or reversals outside this model.

## Automation followed by recorded human activity

A separate cohort contains 8,230 items with exactly one invoice receipt recorded by a batch user. Of these, 8,145 remain after excluding the same adjustments as above. Requiring one strictly later clearing at the same positive recorded value leaves 6,348. In 1,082 items a human-coded Remove Payment Block event at that value fell strictly between receipt and clearing. This is a within-item sequence. It does not establish how many labor minutes were needed, whether an error occurred, whether automation caused further work or how an AI voice agent would perform. Batch processing is the automation observed in this log.

## Independent SQL cross-check

Run `python -B sql_verify.py /path/to/bpi2019.zip` on the same ZIP to recompute the main results by grouping the raw data in SQLite. The program checks the seven invoice statistics (1,022, 603, 173, 972, 1,145, 1,010 and 1,107) and the two payment-block counts. This separate check uses an in-memory database.
