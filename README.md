# TokenProof

Finds cheaper prompts and shows the evidence that behaviour held.

## How it works
1. Your own LLM provider suggests a shorter system prompt.
2. Both prompts run on your test inputs.
3. Rule checks run first; an AI judge compares replies only if they differ.
4. A 95% Wilson interval gives the verdict: approve, reject or need more data.
5. You see token, cost, break-even and energy figures.

## Run locally
```bash
pip install -r requirements-dev.txt
uvicorn api.index:app --reload
pytest
```

## Deploy
Import the repository into Vercel. No environment variables are needed.

## Privacy
API keys are passed through to the chosen provider per request and are not stored
or logged by this code.

## Limits
- "Equivalent" means passed the rules and the judge on your inputs. It is not a guarantee.
- The judge is the same model that answered, and is not yet calibrated against human labels.
- The 90% output limit assumes future inputs resemble the tested ones.
- Energy is a linear estimate with placeholder coefficients, not a measurement.

## Next
Agent loop that proposes and tests several rewrites, judge calibration, measured
energy coefficients, and a benchmark against LLMLingua-2.
