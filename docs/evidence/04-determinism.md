# Determinism after a model re-pin (V8)

Generated 2026-12-05T02:24:48+00:00.

A6 uses no model. Its findings must be identical after the configuration is re-pinned, which is the evidence for the claim in §7.2 that arithmetic, currency and attachment findings are independent of model behaviour.

- configuration before: `rule-based-1.0.0`
- configuration after: `rule-based-9.9.9-repin`
- deterministic findings before: 8
- deterministic findings after: 8
- **identical: True**

```
duplicate_exhibit      P2-E02                 identical content attached under 2 names: E02_er_record.txt, E92_beaco
indexed_not_attached   P2-index-12            Exhibit 12 (Discharge Summary, Harbor Physical Therapy) is listed in t
specials_arithmetic    P2-S031                stated total $11,950.00; the 4 lines above sum to $11,550.00, a differ
superseded_exhibit     P2-E09                 E09_pt_bill.txt (issued 05/02/2026) is superseded by E93_pt_bill_corre
uncited_exhibit        P2-E90                 E90_pharmacy_receipt.txt is attached to the package but no statement i
uncited_exhibit        P2-E91                 E91_intake_notes.txt is attached to the package but no statement in th
uncited_exhibit        P2-E92                 E92_beacon_ed_copy.txt is attached to the package but no statement in 
value_mismatch         P2-S030                letter states $4,820.00; cited passage reads $353.72
```