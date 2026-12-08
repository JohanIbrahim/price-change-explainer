# Cost estimate

**One question** = one click on "Explain with AI" for one product. That makes one chat-completions call with the
changed items and their usable 2026 remarks (`src/explain.py`). Every number below is taken from `logs/runs.jsonl`.

## Run log (2026-12-08)

| | gpt-6-luna (default) | gpt-4.1-mini (compared) |
| --- | --- | --- |
| Successful calls in the log | 10 (1 page test on 200002, 3 development checks, 6 evaluation) | 9 (3 development checks, 6 evaluation) |
| Average tokens in / out per question | 2,392 / 2,874 | 2,375 / 1,438 |
| Largest answer seen (tokens out) | 3,695 | 1,764 |
| Time per question, median / max | 18.1 s / 20.1 s | 21.5 s / 45.4 s |

The log has 21 records in all. Besides the 19 successful calls above, it holds 2 early failures that cost nothing: one
call refused because of `temperature`, and one local Ollama timeout.

## Published prices

Source: OpenAI API pricing, https://developers.openai.com/api/docs/pricing , standard (not batch), short context,
read on **2026-12-08**.

| Model | Input per 1M tokens | Output per 1M tokens |
| --- | --- | --- |
| gpt-6-luna | $0.10 | $0.50 |
| gpt-4.1-mini | $0.40 | $1.60 |

## Cost per question and per month

gpt-6-luna: 2,392 x $0.10 / 1M + 2,874 x $0.50 / 1M = $0.00024 + $0.00144 = **$0.0017 per question**.
gpt-4.1-mini: 2,375 x $0.40 / 1M + 1,438 x $1.60 / 1M = **$0.0033 per question**.

gpt-6-luna writes about twice as many output tokens, probably including hidden reasoning tokens, which are billed as
output. It is still cheaper, because its price per token is much lower.

**Volume.** The company has 12 finished products. Each new SAP costing run means procurement explains every product
that changed, and sales or management then ask about the same products again. Say 5 people x 12 products x about 3
questions each = about 180 questions in a busy month. I round this up to 200.

| Volume per month | gpt-6-luna | gpt-4.1-mini |
| --- | --- | --- |
| 200 questions (expected) | **$0.34** | $0.65 |
| 1,000 questions (busy year-end) | $1.68 | $3.25 |
| 4,400 questions (the built-in cap of 200 a day x 22 working days, the most it can spend) | $7.37 | $14.30 |

**Check against the log.** The 10 gpt-6-luna calls in the log come to $0.0168 at the prices above. The estimate of
10 x $0.0017 is the same $0.0168, so there is no gap. The figures come from averages, so a product with more changed
items costs more. The largest call seen (3,695 tokens out) cost $0.0021, which is 25% above the average.

## Limits that keep the cost down

- The key is the user's own, so the OpenAI account owner pays. The README says so.
- `LLM_MAX_CALLS_PER_DAY` (default 200) stops AI calls on that computer for the day. The page then shows the code-only
  answer, which still has the full comparison and the suppliers' own words.
- Only the changed items' usable 2026 remarks are sent (id, supplier, text). Numbers, file paths and blank or vague
  remarks never leave the computer.

## Failure and load

- **AI slow or down:** all attempts share one 30-second budget (`LLM_TIMEOUT`). After that, the user gets the
  comparison, the item contributions and the raw remarks with file, sheet and row. These are always calculated in code.
- **How many users:** Scenario 1 is a desktop program, so each user runs their own copy. One copy reads all 49 workbooks
  in 2.6 s once, then each product shows in 33–48 ms. So the number of users depends only on the AI account. At about
  18 s per answer, even 10 people asking at once send about 33 requests a minute. The account's limits are on the
  OpenAI limits page. If the service answers "too many requests" (429), the program retries within the same
  30-second budget, then falls back.
