#!/bin/bash

set -euo pipefail

if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi

PUBLIC_PROTOCOL="${PUBLIC_PROTOCOL:-http}"
PUBLIC_HOST="${PUBLIC_HOST:-127.0.0.1}"
API_PORT="${API_PORT:-8010}"
API_URL="${API_URL:-${PUBLIC_PROTOCOL}://${PUBLIC_HOST}:${API_PORT}}"
API_V1="${API_URL}/api/v1"

echo "Checking API health..."
curl -fsS "${API_URL}/health" > /dev/null
echo "API is healthy"

echo "Submitting a test bill..."
response=$(curl -fsS -X POST "${API_V1}/freight-bills" \
  -H "Content-Type: application/json" \
  -d '{
    "carrier_name": "Safexpress Logistics",
    "bill_number": "TEST-API-001",
    "bill_date": "2025-02-15",
    "lane": "DEL-BLR",
    "billed_weight_kg": 850,
    "rate_per_kg": 15,
    "billing_unit": "kg",
    "base_charge": 12750,
    "fuel_surcharge": 1020,
    "gst_amount": 2479,
    "total_amount": 16249
  }')

bill_id=$(echo "$response" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
bill_status=$(echo "$response" | python3 -c 'import json,sys; print(json.load(sys.stdin)["current_status"])')

echo "Created bill: ${bill_id}"
echo "Bill status: ${bill_status}"

echo "Fetching bill details..."
curl -fsS "${API_V1}/freight-bills/${bill_id}" > /dev/null
echo "Bill details endpoint ok"

echo "Fetching review queue..."
curl -fsS "${API_V1}/review-queue?status=pending" > /dev/null
echo "Review queue endpoint ok"

echo "Fetching metrics..."
curl -fsS "${API_URL}/metrics/summary" > /dev/null
echo "Metrics endpoint ok"

echo "API smoke test complete"
