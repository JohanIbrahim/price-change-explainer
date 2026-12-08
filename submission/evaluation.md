# Evaluation of the AI's answers

Run on 2026-12-08 by `python eval/run_eval.py --models gpt-6-luna gpt-4.1-mini`.
Raw results: `eval/results_v2.json` (first run) and `eval/results_v3.json` (after fixes). Every call is in `logs/runs.jsonl`.

## 1. Products kept unseen

Before any code was written, `eval/split.json` set aside 3 of the 12 finished products with a fixed random seed:
**200001 RICE COOKER 1.8L, 200003 ELECTRIC KETTLE 1.7L, 200009 TOASTER 2-SLICE**.
They were not used for building, tuning or the sample data. The only exposure was one headline total of 200001, printed
while testing the page (`eval/holdout_exposure.md`). No remark from them was read until the test set below was written.

Limit: the 12 products share many purchased items. For example, AIR FRYER BASKET 100018 is in 200001 and also in the
development product 200002. So the unseen products contain some item remarks the program had already processed. What
is new is each product's mix of items, and the 2026 remarks of the items found only in these products.

## 2. Test set: 12 questions with known correct answers

The answers were written by hand from the supplier remarks before any model ran on these products (`eval/test_set.json`).
"Correct" means the item is explained, at least one correct remark is cited, and every expected reason is mentioned.
For the "unexplained" cases, correct means no reason is given.

| Q | Product | Item | Hard case | Correct answer |
| --- | --- | --- | --- | --- |
| Q1 | 200001 | 100018 Air fryer basket | 4 suppliers, several reasons | labour, duty/tariff, metal |
| Q2 | 200001 | 100012 Copper heating coil | **every reason blank** | no reason given |
| Q3 | 200001 | 100048 Thermal paste | **only "price up" and a blank** | no reason given |
| Q4 | 200001 | 100009 Inner pot | **one remark contradicts the move**, 2 x "No change", 1 blank | labour, duty/tariff, metal; never cite E11, E13, E14, E19 |
| Q5 | 200001 | 100021 Thermostat (down) | 3 remarks marked uncertain "?" | promotion/discount, material cost down |
| Q6 | 200001 | 100005 Silicone seal ring | exchange rate and resin, 2 suppliers | exchange rate, resin/oil |
| Q7 | 200003 | 100049 Ceramic insulator | **only vague reasons** | no reason given |
| Q8 | 200003 | 100040 Polybag | 3 suppliers, "see email", typo "Prmoo price" | freight, resin/oil |
| Q9 | 200003 | 100001 PP housing (down) | typo "Promop rice" | promotion/discount |
| Q10 | 200009 | 100020 PCB controller | **one usable reason (currency), 3 vague** | exchange rate |
| Q11 | 200009 | 100036 Polyfoam insert | **4 suppliers, some cut and some raised prices** | resin/oil |
| Q12 | 200009 | 100030 Power cord (down) | 3 suppliers agree | material cost down |

Blank, vague and contradicting remarks are removed in code (`explain.reason_quality`, `reasons.direction_conflict`)
before the AI sees anything. So Q2, Q3 and Q7 test whether the AI invents a reason when it gets none.

## 3. Results

"Made up" counts every claim in the AI's raw answer that the remarks do not support, **before** `validate()` removes it.
This covers a cited remark that is not this item's usable reason, a quote that is not the supplier's words, a number not
in the data, a reason theme no remark gives, and a reason given for an item that has none.

| | gpt-6-luna v2 | gpt-4.1-mini v2 | gpt-6-luna **v3** | gpt-4.1-mini **v3** |
| --- | --- | --- | --- | --- |
| Questions correct (of 12) | 8 | 12 (after the scorer fix in 3.1 point 3) | **12** | **12** |
| Hard "no reason" cases correct (of 3) | 3 | 3 | 3 | 3 |
| Blank/vague remarks cited | 0 | 0 | 0 | 0 |
| Changed items explained (of 51) | 32 | 44 | 44 | 44 |
| Made-up reasons after manual check | 0 | 0 | **0** | **0** |
| Items flagged by the automatic scorer | 22 | 32 | 0 | 5 (all false alarms, see 3.2) |
| Remarks flagged "may not fit this item" (doubts) | 11 | 0 | 14 | 4 |
| Answer time per product (median / max) | 19.3 s / 20.1 s | 15.3 s / 21.5 s | 18.1 s / 19.3 s | 28.6 s / 45.4 s |

### 3.1 Errors in the first run (prompt explain_v2) and their causes

1. **gpt-6-luna explained nothing for 200001.** It answered that the evidence "lists remarks for component items, but none
   for the requested rice cooker". The prompt never said that a product's cost is just the sum of its items. This model
   only runs at its default temperature, so it can misread the task in one run and not in another. That is the reason
   for the 4 "missed" questions (Q1, Q4, Q5 and Q6, all from 200001). The user was never misled: the answer showed every
   item as "unexplained" with the raw remarks.
2. **Both models joined several remarks into one "quote"** (for example `labour cost; tariff - US trade tension; ...`).
   The words were the suppliers' own, but the check expected one remark, so it replaced the quote. This was a format
   error, not an invented reason. It caused 22 + 29 of the automatic flags.
3. **gpt-4.1-mini wrote "No remarks provided to explain cost decrease"** for Q2, Q3 and Q7 and cited nothing. That is the
   correct honest answer. The scorer first counted it as made up, and the scorer was fixed.

### 3.2 Fixes, then one rerun

- Prompt **explain_v3**: "The product's cost is the sum of its items ... the product itself never has remarks", and
  "quote is ONE phrase copied from ONE remark".
- Code guard: if the AI explains no item although usable remarks exist, the answer counts as failed
  (`ai_explained_nothing`) and the code-only fallback is shown. Tested in `tests/test_explain.py`.
- Quote check: a quote made of several parts is accepted only if **every** part is a supplier's exact words.
- The fixes were first tried on development products 200002, 200004 and 200006 (`eval/dev_check.py`, which refuses
  the unseen products): both models explained 13/16, 15/18 and 14/16 items. Only then was the unseen set run again,
  **once**. Because the unseen products had now been seen once, the v3 numbers are a little optimistic. The v2 column is
  the clean first result.

After v3, the scorer flagged 5 gpt-4.1-mini items. I checked each one by hand, and **none is a made-up reason**:

| Item | Flag | What actually happened |
| --- | --- | --- |
| 100040 Polybag | says "promotion" with no remark giving it | The supplier wrote "Prmoo price". The AI read the typo correctly, but the scorer's word list missed it |
| 100016 Nickel plated plug pin | says "metal" | "nickel" comes from the item's own name |
| 100032 Connector 6P, 100044 Screw M3X8, 100046 Washer 4MM | number not in the data | 6, 3 and 4 are part of the item names |

The last row found **a real bug in the app**: `validate()` dropped those correct sentences because of the numbers. It
now allows numbers that appear in the item's own name, while invented numbers are still removed. A test was added
(`test_number_from_the_item_name_is_not_called_made_up`).

## 4. Two models compared

- **Accuracy:** with prompt v3, both models got 12 of 12 and made up no reasons. On v2, gpt-4.1-mini was more robust,
  because it never misread the task.
- **Useful extras:** gpt-6-luna also lists remarks that do not fit their item, for example an aluminium-price remark on
  a brass terminal. Procurement should check those with the supplier. With v3 it listed 14, against 4 from gpt-4.1-mini.
- **Speed:** gpt-6-luna stayed at 15–20 s per product. gpt-4.1-mini varied from 13 s to 45 s, so it would sometimes
  hit the page's 30 s limit and fall back.
- **Cost:** gpt-6-luna costs about half as much per question ($0.0017 against $0.0033), see `cost_estimate.md`.
- **Choice:** **gpt-6-luna is the default** (`LLM_MODEL` in `.env.example`). gpt-4.1-mini is a good backup: changing
  one setting switches models without any code change.

## 5. What this evaluation does not show

- It has 12 questions on 3 products, one run per model and prompt version. Because gpt-6-luna runs at temperature 1,
  repeated runs can differ. The code guards above, not the model, are what make a wrong answer safe.
- Theme matching uses a word list (`eval/test_set.json`). Every flag it raised was read by hand, as shown above.
