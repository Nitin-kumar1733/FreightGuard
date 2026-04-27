# Quick Start

## Start locally

```bash
make up
```

Open:
- UI: [http://127.0.0.1:4000](http://127.0.0.1:4000)
- Add Bills: [http://127.0.0.1:4000/add-bills](http://127.0.0.1:4000/add-bills)
- API docs: [http://127.0.0.1:8010/docs](http://127.0.0.1:8010/docs)

## Check health

```bash
make health
```

## Submit one bill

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

## Import many bills

```bash
curl -X POST http://127.0.0.1:8010/api/v1/freight-bills/import \
  -H "Content-Type: application/json" \
  -d '{"bills":[{"carrier_name":"Safexpress Logistics","bill_number":"SFX/2025/00234","bill_date":"2025-02-15","lane":"DEL-BLR","billed_weight_kg":850,"rate_per_kg":15,"billing_unit":"kg","base_charge":12750,"fuel_surcharge":1020,"gst_amount":2479,"total_amount":16249}]}'
```

## Upload a file

```bash
curl -X POST http://127.0.0.1:8010/api/v1/freight-bills/upload \
  -F "file=@bills.csv"
```

## OpenAI instead of Ollama

```bash
LLM_PROVIDER=openai OPENAI_API_KEY=your_key_here make up-openai
```
