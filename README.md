# TokenProof

Finds cheaper prompts and shows the evidence that behaviour held.

## How it works
1. Your own LLM provider suggests a shorter system prompt.
2. Both prompts run on your test inputs.
3. Rule checks run first; an AI judge compares replies only if they differ.
4. A 95% Wilson interval gives the verdict: approve, reject or need more data.
5. You see token, cost, break-even and energy figures.

## Using the app
1. Get a key from [Groq](https://console.groq.com/keys). Optionally get a second one from
   [Google AI Studio](https://aistudio.google.com/apikey) as a backup.
2. Paste the keys into the page, or set them on the server (below) and enter the app password.
   Model names change, so edit them if a provider rejects one.
3. Click **Load example**, **Suggest a shorter prompt**, then **Run the proof**.

With a 90% required match rate you need at least 35 cases that all pass before the
verdict can be **approve**. The 10-case example will show **need more data**.

## Backup provider
If the first provider returns a rate limit (429), a server error or cannot be reached,
the whole test case is rerun on the backup, so both prompts are always compared on the
same model. The report lists which models ran. Results pooled across two models are
harder to interpret, and cost uses one set of prices, so prefer a single-model run for
numbers you publish.

## Run locally
```bash
pip install -r requirements-dev.txt
uvicorn app:app --reload
pytest
```

## Deploy
Import the repository into Vercel. To use server keys, add these under
Settings, Environment Variables, then redeploy:

| Name | Value |
|---|---|
| `APP_PASSWORD` | A long random password you choose |
| `GROQ_API_KEY` | Your Groq key |
| `GEMINI_API_KEY` | Your Google AI Studio key |
| `OPENROUTER_API_KEY` | Optional |

Server keys are disabled unless `APP_PASSWORD` is set. Without these variables,
users bring their own keys.

For local runs: `cp .env.example .env`, fill it in, then
`uvicorn app:app --reload --env-file .env`.

## Privacy
API keys are passed through to the chosen provider per request and are not stored
or logged by this code.

## Limits
- "Equivalent" means passed the rules and the judge on your inputs. It is not a guarantee.
- The judge is the same model that answered, and is not yet calibrated against human labels.
- The 90% output limit assumes future inputs resemble the tested ones.
- Energy is a linear estimate with placeholder coefficients, not a measurement.

## Changelog
- v1.2.3: retry the report on network failure without rerunning tests.
- v1.2.2: errors name the empty or invalid field.
- v1.2.1: fix API routes returning 404 on Vercel.
- v1.2: server keys from environment variables, protected by an app password.
- v1.1: optional backup provider.
- v1: rewrite, comparison tests and report.

## Next
Agent loop that proposes and tests several rewrites, judge calibration, measured
energy coefficients, and a benchmark against LLMLingua-2.
