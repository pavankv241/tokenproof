# TokenProof

Finds cheaper LLM prompts and only approves them with evidence that behaviour held.

**Live:** https://tokenproof-gamma.vercel.app/

**Question it answers:** can a system prompt be made shorter without making the answers worse?

## Results so far
31 December 2026, customer message classification (billing, bug, other), exact-match
answers, messages written for this demo.

| Run | Shorter prompt | Verdict | Input tokens per call |
|---|---|---|---|
| Agent, 3 rounds | `Classify the message: billing, bug, other. Reply with only the lowercase category name.` 40 of 40 held-out | Approve | 74 → 29 (61% fewer), Gemini |
| Agent, stopped at first pass (earlier version) | 40 of 40 held-out | Approve | 92 → 77 (16% fewer), two models |
| Hand-written prompt | 36 of 36 | Approve | 93 → 58 (38% fewer), two models |
| An earlier shorter prompt | 28 of 36, original 36 of 36 | Rejected under current rules | 75 → 57, two models |

Token counts differ between models, so compare the two numbers within a run, not across
runs. This is one simple task with a deliberately wordy original, not a benchmark.

## Using the app
1. Get a key from [Groq](https://console.groq.com/keys), and optionally a backup key from
   [Google AI Studio](https://aistudio.google.com/apikey).
2. Paste the keys into the page, or set them on the server and enter the app password.
3. Choose an example task and click **Load example**.

**Test one prompt:** **Suggest a shorter prompt** (or write your own), then **Run the proof**.

**Let the agent work:** click **Run the agent**. It proposes, tests, learns from its mistakes
and tries again, then checks the best prompt on messages it never saw.

| Action | Model calls with the example |
|---|---|
| Run the proof | 72, plus 1 for a suggestion |
| Run the agent, 1 round | about 117 (1 proposal, 36 tests, 80 final-check calls) |
| Run the agent, 3 rounds (default) | up to about 191 |

The agent stops at the first perfect score, to save calls. Tick **keep looking for a shorter
prompt** to spend the remaining rounds on a shorter one. A round
stops testing as soon as its prompt cannot be kept (the 4th mistake of 36 at 90%, or the 1st
once a perfect prompt exists), so failing attempts cost less. The final check always runs in full, because
stopping it early would distort the statistics.

Free tiers can hit rate limits. Finished calls are saved in your browser, so clicking the same
button again resumes, even after a reload. **Clear saved progress** starts fresh.

Replies to the original prompt are also saved, per model. Checking a different shorter prompt
on the same messages then calls only the new prompt.

## Tasks
| Task | Answer | Test / final-check messages | Calls: agent 1 round / 3 rounds |
|---|---|---|---|
| Classification | one of three labels | 36 / 40 | about 117 / up to 191 |
| Extraction | JSON: category, amount, order ID, urgent | 40 / 60 | about 161 / up to 284 |

JSON answers are compared field by field. Field order, spacing and code fences are ignored;
types are not, so `"499"` does not match `499`. All messages are made up.

First real extraction run (31 December 2026, 1 round, two models): 39 of 40 test messages, then
55 of 60 held-out against 59 of 60 for the original. **Need more data.** Input tokens 323 → 294
(9% fewer). The agent's prompt lost the rule that order IDs are written in uppercase. Afterwards
one unclear held-out message ("Can we pay by bank transfer?") was reworded, so later runs are not
exactly comparable.

Second run (same day, 3 rounds): each round scored 38 of 40 and the shortest (round 2) was
kept. It got 56 of 60 held-out against 58 of 60 for the original, on Gemini. **Need more data:**
the accuracy change could be as low as -11.4 points, just past the 10 allowed. Input tokens
310 → 236 (24% fewer). The order ID rule was recovered; all four misses were `category`, mostly
where `bug` and `other` are close.

After these runs the extraction task got a clearer definition of `bug` and 60 new final-check
messages, so earlier extraction figures are not comparable with later ones. The new messages
were written by the same author after seeing the earlier mistakes, so they are not an
independent test set.

Third run (2 January 2027, with the clearer prompt and new messages): rounds scored 37, 39 and
39 of 40; the extra round combining their fixes scored 40 of 40. It got 60 of 60 held-out, as
did the original. **Approve.** Input tokens 409 → 371 (9% fewer), output 62 → 61. The run used
Gemini and Groq. The prompt is safe to swap on this set, but the saving is small. When two imperfect
rounds tie for best, the agent now takes one extra round to combine their fixes.

## Roadmap

### Built
| Area | What exists |
|---|---|
| Rewriting | One-click suggestion from your provider |
| Agent loop | Propose, test, read failures, retry; round limit; refusal of bad candidates |
| Held-out check | The final prompt is judged on messages the agent never sees |
| Verification | Exact-match accuracy, Wilson intervals, conservative paired non-inferiority, rule checks, AI judge when there are no answers |
| Economics | API-reported tokens, cost per call, break-even, 90% output limit |
| Reliability | Backup provider, retries, resume, report retry |
| Security | Keys from environment variables behind an app password; fixed provider URL list |
| Delivery | FastAPI and one HTML page on Vercel; tests in GitHub Actions |

### Partly built
| Area | What is missing |
|---|---|
| Energy | A linear placeholder estimate; nothing is measured |
| AI judge | Not calibrated against human labels |
| Datasets | Two small made-up sets: 76 classification and 100 extraction cases |

### To build, in order
| # | Work | Done when |
|---|---|---|
| 1 | Record real agent runs | Several runs per model, with rounds used, verdict and tokens saved |
| 2 | Grow both datasets | At least 200 cases per task, split into development and held-out |
| 3 | Baseline comparison: section removal and LLMLingua-2 | A table of accuracy and tokens for each method on the same held-out cases |
| 4 | Better statistics | Score-based paired interval (Tango), bootstrap for savings, sequential testing to save calls |
| 5 | Multi-objective search | Several candidates per round; Pareto front of accuracy, tokens and latency |
| 6 | Energy measurement | GPU power sampled on Colab with an open model; coefficients fitted and error reported |
| 7 | Server-side experiments | Runs stored in a database, so reloading loses nothing |
| 8 | API and SDK | Another app can submit a prompt and test set and get a verdict |
| 9 | Specialist agents | Only if they beat the single agent on held-out cases |

**The core project is complete after step 3:** a working agent, honest verification and a
comparison with an existing method. Steps 4 to 9 are research and product extensions.

### Out of scope for now
Thermal modelling, a command-line tool and a research paper.

## Baseline comparison (in progress)
[`notebooks/llmlingua_baseline.ipynb`](notebooks/llmlingua_baseline.ipynb)
([open in Colab](https://colab.research.google.com/github/pavankv241/tokenproof/blob/main/notebooks/llmlingua_baseline.ipynb))
compresses the original prompts with LLMLingua-2. Each result is then tested with **Run the
proof** on the same final-check messages. No results are recorded yet.

## Technical design

### Parts
| File | Role |
|---|---|
| `app.py` | API endpoints, key handling, backup, report |
| `tokenproof_core/agent.py` | What the model is asked, which candidates are refused, when to stop |
| `tokenproof_core/stats.py` | Intervals, verdicts, cost and energy formulas |
| `tokenproof_core/checks.py` | Exact-match, JSON field and rule checks |
| `tokenproof_core/examples.py` | The made-up example data |
| `tokenproof_core/llm.py` | OpenAI-compatible client for Groq, Gemini and OpenRouter |
| `public/index.html` | The page; drives the loop one request at a time |

### Endpoints
| Endpoint | Model calls | Returns |
|---|---|---|
| `POST /api/rewrite` | 1 | A shorter prompt |
| `POST /api/case` | 2, or 3 with the judge | Old and new replies and whether the case passed |
| `POST /api/agent/step` | 0 or 1 | `test`, `rejected`, `finish` or `give_up` |
| `POST /api/agent/try` | 1 | Whether a candidate answered one case correctly |
| `POST /api/report` | 0 | Verdict, intervals, tokens, cost, energy estimate |

The server keeps no state. The page holds the history and sends it with each step, which
keeps every request short enough for serverless hosting.

### Agent loop
```
propose a shorter prompt  ──► refused? (empty, not shorter, repeated, copies a test message)
        ▲ rounds left             │ no
        │                         ▼
   read mistakes  ◄────────  test on development cases
                                  │ perfect score, or rounds used up
                                  ▼
                    final check on held-out cases ──► approve / reject / need more data
```
The language model only writes prompts. Code decides what is refused, when to stop and
which attempt is kept: the most accurate, then the shortest, and only if it meets the
required rate on the development cases. This is a single evaluator-optimizer loop, not a
multi-agent system.

### Verdicts
**With correct answers** both prompts are scored by exact match, or field by field for JSON.

- Accuracy change bound: `lower(only new right) − upper(only old right)`, using 95% Wilson
  bounds. The bound is conservative.
- **Approve:** the lower bound is above minus the allowed drop (default 10 points), and the
  new prompt's accuracy meets the required rate (default 90%).
- **Reject:** the whole range is below the allowed drop, or the upper bound of the new
  prompt's accuracy is below the required rate.
- **Need more data:** otherwise. With no disagreements you need at least 35 cases.

This suits classification and extraction, not summaries.

**Without correct answers** rule checks and an AI judge measure whether the two replies
match. This shows consistency, not correctness.

### Other formulas
- Cost per call: `(input tokens × input price + output tokens × output price) / 1,000,000`
- Break-even calls: `money spent optimising / saving per call`
- 90% output limit: split conformal, the `ceil((n+1) × 0.9)`-th smallest output length
- Energy: `input tokens × 0.1 J + output tokens × 0.5 J`, assumed coefficients

## Backup provider
On a rate limit (429), server error or network failure, the call or test case is rerun on
the backup. In **Run the proof**, both prompts of a case always use the same model. The
report lists which models ran. Use one model for numbers you publish: agent testing and
results mixed across models are harder to interpret.

## Run locally
```bash
pip install -r requirements-dev.txt
uvicorn app:app --reload
pytest
```
For server keys locally: `cp .env.example .env`, fill it in, then
`uvicorn app:app --reload --env-file .env`.

## Deploy
Import the repository into Vercel. To use server keys, add these under
Settings, Environment Variables, then redeploy:

| Name | Value |
|---|---|
| `APP_PASSWORD` | A long random password you choose |
| `GROQ_API_KEY` | Your Groq key |
| `GEMINI_API_KEY` | Your Google AI Studio key |
| `OPENROUTER_API_KEY` | Optional |

Server keys are disabled unless `APP_PASSWORD` is set. Without these variables, users bring
their own keys.

## Privacy
API keys are passed through to the chosen provider per request and are not stored or logged
by this code. Test messages and prompts are sent to that provider, so use public or made-up
data on free tiers.

## Limits
- "Approve" covers your test cases and one model. It is not a guarantee.
- Reusing held-out messages after seeing their results makes the final check weaker.
- The 90% output limit assumes future inputs resemble the tested ones.
- Energy is an estimate with placeholder coefficients.

## Changelog
- v3.4: the agent stops at a perfect score unless asked to keep shortening.
- v3.3: saved replies to the original prompt are reused, so checking another shorter prompt needs half the final-check calls.
- v3.2: 60 final-check messages instead of 120 to fit free limits; short rate-limit errors; no retries once quotas are used up.
- v3.1: clearer task definitions, 60 fresh final-check messages, extra round to combine tied attempts, progress saved in the browser.
- v3.0: email extraction task with JSON field scoring and a task picker.
- v2.2: after a prompt passes, the agent uses its remaining rounds to find a shorter one.
- v2.1: the agent stops testing a prompt once it cannot pass.
- v2.0: agent loop with held-out final check, new recorded result, roadmap and design notes.
- v1.3.2: reject a shorter prompt whose accuracy is clearly below the required rate.
- v1.3.1: the backup reason shows the status only, not the provider's error text.
- v1.3: correct answers, paired accuracy comparison, 36-case example, resume, backup reason.
- v1.2.3: retry the report on network failure without rerunning tests.
- v1.2.2: errors name the empty or invalid field.
- v1.2.1: fix API routes returning 404 on Vercel.
- v1.2: server keys from environment variables, protected by an app password.
- v1.1: optional backup provider.
- v1: rewrite, comparison tests and report.
