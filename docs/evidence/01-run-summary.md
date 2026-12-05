# Run summary

Generated 2026-12-05T02:24:47+00:00 by `python -m throughline evidence`.


## P1 - `corpus/P1-clean`

Adapter `rule-based-1.0.0`, configuration `t1:locate=0.28,abstain=0.55`.

- 11 statements, 4 findings, 75 recorded events
- examination status: {'supported': 3, 'uncertain': 4, 'unsupported': 3, 'not_examined': 1}
- findings: {'unsupported_assertion': 3, 'low_confidence_match': 1}

  - `F-00016` **unsupported_assertion** - no passage in the 4 registered exhibits supports this statement
  - `F-00021` **low_confidence_match** - a passage was located at confidence 0.439, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00024` **unsupported_assertion** - no passage in the 4 registered exhibits supports this statement
  - `F-00029` **unsupported_assertion** - no passage in the 4 registered exhibits supports this statement

## P2 - `corpus/P2-demo`

Adapter `rule-based-1.0.0`, configuration `t1:locate=0.28,abstain=0.55`.

- 38 statements, 17 findings, 255 recorded events
- examination status: {'supported': 17, 'uncertain': 14, 'not_examined': 4, 'mismatched': 2, 'unsupported': 1}
- findings: {'indexed_not_attached': 1, 'low_confidence_match': 7, 'unsupported_assertion': 2, 'value_mismatch': 1, 'specials_arithmetic': 1, 'superseded_exhibit': 1, 'duplicate_exhibit': 1, 'uncited_exhibit': 3}

  - `F-00001` **indexed_not_attached** - Exhibit 12 (Discharge Summary, Harbor Physical Therapy) is listed in the exhibit index but no file was submitted
  - `F-00044` **low_confidence_match** - a passage was located at confidence 0.5, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00055` **low_confidence_match** - a passage was located at confidence 0.528, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00062` **low_confidence_match** - a passage was located at confidence 0.519, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00069` **low_confidence_match** - a passage was located at confidence 0.357, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00076` **low_confidence_match** - a passage was located at confidence 0.329, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00079` **low_confidence_match** - a passage was located at confidence 0.547, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00082` **low_confidence_match** - a passage was located at confidence 0.502, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00093` **unsupported_assertion** - no passage in the 15 registered exhibits supports this statement
  - `F-00102` **unsupported_assertion** - no passage in the 15 registered exhibits supports this statement
  - `F-00103` **value_mismatch** - letter states $4,820.00; cited passage reads $353.72
  - `F-00104` **specials_arithmetic** - stated total $11,950.00; the 4 lines above sum to $11,550.00, a difference of $400.00
  - `F-00105` **superseded_exhibit** - E09_pt_bill.txt (issued 05/02/2026) is superseded by E93_pt_bill_corrected.txt; this is a proposal and is not settled until a person confirms it
  - `F-00106` **duplicate_exhibit** - identical content attached under 2 names: E02_er_record.txt, E92_beacon_ed_copy.txt; no copy is selected or removed
  - `F-00107` **uncited_exhibit** - E90_pharmacy_receipt.txt is attached to the package but no statement in the letter cites it
  - `F-00108` **uncited_exhibit** - E91_intake_notes.txt is attached to the package but no statement in the letter cites it
  - `F-00109` **uncited_exhibit** - E92_beacon_ed_copy.txt is attached to the package but no statement in the letter cites it

## P3 - `corpus/P3-hard`

Adapter `rule-based-1.0.0`, configuration `t1:locate=0.28,abstain=0.55`.

- 16 statements, 7 findings, 104 recorded events
- examination status: {'unsupported': 5, 'uncertain': 5, 'not_examined': 2, 'supported': 4}
- findings: {'unreadable_exhibit': 1, 'unsupported_assertion': 5, 'low_confidence_match': 1}

  - `F-00001` **unreadable_exhibit** - binary content; not a readable document
  - `F-00020` **unsupported_assertion** - no passage in the 5 registered exhibits supports this statement
  - `F-00023` **unsupported_assertion** - no passage in the 5 registered exhibits supports this statement
  - `F-00028` **low_confidence_match** - a passage was located at confidence 0.519, below the 0.55 needed to report support; the proposed passage is attached for review
  - `F-00031` **unsupported_assertion** - no passage in the 5 registered exhibits supports this statement
  - `F-00036` **unsupported_assertion** - no passage in the 5 registered exhibits supports this statement
  - `F-00043` **unsupported_assertion** - no passage in the 5 registered exhibits supports this statement

No statement appears without a status, and no line above states that a package is clean (V1).
