# FreightGuard

FreightGuard is a freight bill validation system with a LangGraph-backed review workflow. It ingests freight bills, matches them against carrier and contract data, validates billing details, and either auto-processes them or routes them into a human review queue.

![FreightGuard architecture](docs/assets/freightguard-architecture.svg)

## Visual Overview

![FreightGuard workflow](docs/assets/freightguard-ui-flow.svg)

## Prerequisites

- Docker Desktop running
- free local ports:
  - `4000` for the UI
  - `8010` for the API
  - `11434` for Ollama

## Local Run

FreightGuard supports two LLM modes:
- `ollama` for local model inference
- `openai` for OpenAI API integration

The stack always runs with these fixed URLs:
- API: [http://127.0.0.1:8010](http://127.0.0.1:8010)
- Docs: [http://127.0.0.1:8010/docs](http://127.0.0.1:8010/docs)
- UI: [http://127.0.0.1:4000](http://127.0.0.1:4000)
- Add Bills: [http://127.0.0.1:4000/add-bills](http://127.0.0.1:4000/add-bills)

### Start with Ollama

1. Create your local environment file:

```bash
cp .env.example .env
```

2. Start the full stack:

```bash
make up
```

This builds and starts:
- PostgreSQL
- Ollama
- API
- UI

3. Pull the Ollama model used by the app:

```bash
docker exec -it freightguard_ollama ollama pull llama3.2:3b
```

4. Check health:

```bash
make health
```

Notes:
- the app container starts even before the model is pulled
- bill processing that needs carrier normalization will fail until the model exists in Ollama

### Start with OpenAI

1. Create your local environment file:

```bash
cp .env.example .env
```

2. Add your OpenAI API key to `.env`:

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_key_here
```

3. Start the OpenAI-backed stack:

```bash
make up-openai
```

4. Check health:

```bash
make health
```

Notes:
- `make up-openai` starts `postgres`, `app`, and `ui`
- the local Ollama service is skipped in this mode

### Stop the stack

```bash
make down
```

## Health Check

```bash
make health
```

## Submit Bills

### Single bill

```bash
curl -X POST http://127.0.0.1:8010/api/v1/freight-bills \
  -H "Content-Type: application/json" \
  -d '{
    "carrier_name": "Safexpress Logistics",
    "bill_number": "SFX/2025/00234",
    "bill_date": "2025-02-15",
    "lane": "DEL-BLR",
    "billed_weight_kg": 850,
    "rate_per_kg": 15,
    "billing_unit": "kg",
    "base_charge": 12750,
    "fuel_surcharge": 1020,
    "gst_amount": 2479,
    "total_amount": 16249
  }'
```

### Batch JSON import

```bash
curl -X POST http://127.0.0.1:8010/api/v1/freight-bills/import \
  -H "Content-Type: application/json" \
  -d '{
    "bills": [
      {
        "carrier_name": "Safexpress Logistics",
        "bill_number": "SFX/2025/00234",
        "bill_date": "2025-02-15",
        "lane": "DEL-BLR",
        "billed_weight_kg": 850,
        "rate_per_kg": 15,
        "billing_unit": "kg",
        "base_charge": 12750,
        "fuel_surcharge": 1020,
        "gst_amount": 2479,
        "total_amount": 16249
      }
    ]
  }'
```

### File upload

```bash
curl -X POST http://127.0.0.1:8010/api/v1/freight-bills/upload \
  -F "file=@bills.json"
```

Supported upload formats:
- `.json`
- `.csv`

## UI Flow

From the UI:
- Dashboard: monitor counts and automation status
- Add Bills: manual form, pasted JSON, or file upload
- Review Queue: inspect bills that require human action

## Useful Commands

- `make logs`: follow backend app logs
- `make logs-all`: follow logs for every service in the stack
- `make test`: run backend pytest tests inside the app container
- `make seed`: rerun the database seed script
- `make shell`: open a shell inside the app container
- `make db-shell`: open a PostgreSQL shell connected to the FreightGuard database
- `make rebuild`: stop the stack and rebuild/start containers again
