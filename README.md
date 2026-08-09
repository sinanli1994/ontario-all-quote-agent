# Ontario All-Quote Agent

Ontario All-Quote Agent is a local, personal-use MVP for organizing Ontario auto-insurance quote shopping. It records consent, keeps one driver/one vehicle profile encrypted, plans deterministic human routes, stores redacted evidence, normalizes quote results, and produces a coverage comparison.

It does **not** purchase or bind insurance. It has no browser automation, automated voice calls, or frontend in this milestone.

## Safety boundary

- Use the system only for your own insurance shopping and provide truthful information to insurers, brokers, and agents.
- Never put a real profile, licence, address, VIN, DOB, claims history, raw screenshot, recording, or unredacted document in source control, logs, demos, screenshots, traces, or submitted datasets.
- The private profile is encrypted locally with Fernet. The key belongs only in the ignored `.env`; losing it makes the stored profile unrecoverable.
- Only upload screenshots that you have already redacted. The server removes image metadata but cannot reliably detect visible personal information.
- Use synthetic data for tests and demonstrations.
- Stop every external route before purchasing, payment, account creation, or policy binding.

## Setup

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Copy `.env.example` to `.env` and replace `PROFILE_ENCRYPTION_KEY` with the generated value. Do not commit `.env`.

Run locally:

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Use the local OpenAPI interface at `http://127.0.0.1:8000/docs`. Do not take screenshots of live profile entry or real quote responses.

Run tests:

```bash
pytest
```

## Architecture

- `app/models`: canonical Pydantic domain and API models. `MarketStatus` is the single official 13-value market outcome enum.
- `app/database`: explicit SQLite connections, schema version 1, and concrete repository methods; no ORM.
- `app/services`: encrypted intake, registry loading, route planning, evidence writing, orchestration, normalization, and comparison.
- `app/adapters/human.py`: returns public website/telephone instructions and a stop-before-bind checkpoint. It does not launch or automate anything.
- `data/markets.json`: a timestamped, curated registry seed separating underwriter, group, brand, distributor, and distinct rate source.
- `evidence`: ignored local storage for canonical structured receipts and pre-redacted screenshot artifacts.

The API response from `/api/v1/sessions/{session_id}/comparison` separates comparable quotes, non-comparable quotes, estimates, market outcomes, and a coverage matrix. It is presentation-neutral so a small UI can be added later without moving domain logic into a frontend.

## Workflow

1. Save the encrypted one-driver/one-vehicle profile with `POST /api/v1/profile`.
2. Create a session with all consent acknowledgements using `POST /api/v1/sessions`.
3. Create the deterministic plan at `POST /api/v1/sessions/{session_id}/plan`.
4. Follow each human route manually and stop before purchase or binding.
5. Optionally attach a pre-redacted screenshot at `POST /api/v1/attempts/{attempt_id}/evidence`.
6. Submit exactly one official outcome and its structured details at `POST /api/v1/attempts/{attempt_id}/outcome`.
7. Review the ledger at `GET /api/v1/sessions/{session_id}/comparison`.

Every completed market attempt receives structured evidence automatically. Quote references are allowed in quote results and evidence, but request bodies and quote details are not logged.

## Registry maintenance

The included channels are a small snapshot, not exhaustive Ontario market coverage. Before changing `last_verified_at`, confirm the public route and legal/intermediary facts from official sources. Do not infer identical rates from a shared insurer group or brand: deduplication uses only `distinct_rate_source_id`.

If a website or telephone route still works manually, keep it as a human route. Deferred automation is not a negative market outcome. Use `unresolved` when the current route or factual reason has not been established.

## Local deletion

`DELETE /api/v1/profile` deletes the encrypted profile. To remove all local shopping history, stop the app and delete the ignored SQLite database and the ignored contents of `evidence/`. Keep `.gitkeep` if you want the directory retained.

