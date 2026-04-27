# FreightGuard Testing Guide

This guide covers:
- runtime URLs
- API endpoints
- request input schemas
- sample `curl` commands
- sample file formats
- UI testing flow

## Runtime URLs

After starting the stack with:

```bash
make up
```

Use:
- UI: `http://<PUBLIC_HOST>:<UI_PORT>`
- Add Bills: `http://<PUBLIC_HOST>:<UI_PORT>/add-bills`
- API: `http://<PUBLIC_HOST>:<API_PORT>`
- API Docs: `http://<PUBLIC_HOST>:<API_PORT>/docs`

For your VM configuration:
- UI: [http://10.247.4.136:4000](http://10.247.4.136:4000)
- Add Bills: [http://10.247.4.136:4000/add-bills](http://10.247.4.136:4000/add-bills)
- API: [http://10.247.4.136:8010](http://10.247.4.136:8010)
- API Docs: [http://10.247.4.136:8010/docs](http://10.247.4.136:8010/docs)

## API Testing

### 1. Health Check

```bash
curl http://10.247.4.136:8010/health
```

Expected:
- HTTP `200`
- service health JSON

### 2. Metrics Summary

```bash
curl http://10.247.4.136:8010/metrics/summary
```

Expected:
- freight bill counts
- review queue counts
- automation metrics

## Core Input Schema

The main bill payload used by:
- `POST /api/v1/freight-bills`
- `POST /api/v1/freight-bills/import`
- `POST /api/v1/freight-bills/upload`

### Freight Bill Input

```json
{
  "carrier_id": "optional string",
  "carrier_name": "string",
  "bill_number": "string",
  "bill_date": "YYYY-MM-DD",
  "shipment_reference": "optional string",
  "lane": "ORIGIN-DESTINATION",
  "billed_weight_kg": 850,
  "rate_per_kg": 15,
  "billing_unit": "kg",
  "base_charge": 12750,
  "fuel_surcharge": 1020,
  "gst_amount": 2479,
  "total_amount": 16249,
  "idempotency_key": "optional string"
}
```

### Field Rules

- `carrier_name`: required
- `bill_number`: required, minimum 3 characters
- `bill_date`: required, ISO date
- `lane`: required, must contain `-`, for example `DEL-BLR`
- `billed_weight_kg`: required, `> 0`
- `rate_per_kg`: required, `>= 0`
- `billing_unit`: optional, defaults to `kg`
- `base_charge`: required, `>= 0`
- `fuel_surcharge`: required, `>= 0`
- `gst_amount`: required, `>= 0`
- `total_amount`: required, `> 0`

## Endpoint Tests

### 3. Submit One Bill

Endpoint:

```txt
POST /api/v1/freight-bills
```

Test:

```bash
curl -X POST http://10.247.4.136:8010/api/v1/freight-bills \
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

Expected response shape:

```json
{
  "id": "uuid",
  "carrier_id": null,
  "carrier_name_raw": "Safexpress Logistics",
  "bill_number": "SFX/2025/00234",
  "bill_date": "2025-02-15",
  "shipment_reference": null,
  "lane": "DEL-BLR",
  "billed_weight_kg": 850,
  "rate_per_kg": 15,
  "billing_unit": "kg",
  "base_charge": 12750,
  "fuel_surcharge": 1020,
  "gst_amount": 2479,
  "total_amount": 16249,
  "current_status": "approved",
  "submitted_at": "timestamp"
}
```

Note:
- `current_status` may be `approved`, `disputed`, `awaiting_review`, `flagged`, or another workflow status depending on data quality.

### 4. Import Multiple Bills as JSON

Endpoint:

```txt
POST /api/v1/freight-bills/import
```

Input schema:

```json
{
  "bills": [
    {
      "carrier_name": "string",
      "bill_number": "string",
      "bill_date": "YYYY-MM-DD",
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
}
```

Test:

```bash
curl -X POST http://10.247.4.136:8010/api/v1/freight-bills/import \
  -H "Content-Type: application/json" \
  -d '{
    "bills": [
      {
        "carrier_name": "Safexpress Logistics",
        "bill_number": "BATCH-001",
        "bill_date": "2025-02-15",
        "lane": "DEL-BLR",
        "billed_weight_kg": 850,
        "rate_per_kg": 15,
        "billing_unit": "kg",
        "base_charge": 12750,
        "fuel_surcharge": 1020,
        "gst_amount": 2479,
        "total_amount": 16249
      },
      {
        "carrier_name": "Delhivery Freight",
        "bill_number": "BATCH-002",
        "bill_date": "2025-02-18",
        "lane": "BLR-CHN",
        "billed_weight_kg": 1200,
        "rate_per_kg": 8.7,
        "billing_unit": "kg",
        "base_charge": 10440,
        "fuel_surcharge": 730.8,
        "gst_amount": 2010.74,
        "total_amount": 13181.54
      }
    ]
  }'
```

Expected response shape:

```json
{
  "submitted_count": 2,
  "failed_count": 0,
  "results": [
    {
      "bill_number": "BATCH-001",
      "success": true,
      "freight_bill_id": "uuid",
      "status": "approved",
      "error": null
    }
  ]
}
```

### 5. Upload Bills from File

Endpoint:

```txt
POST /api/v1/freight-bills/upload
```

Supported file types:
- `.json`
- `.csv`

#### JSON File Format

One bill:

```json
{
  "carrier_name": "Safexpress Logistics",
  "bill_number": "FILE-001",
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
```

Multiple bills:

```json
[
  {
    "carrier_name": "Safexpress Logistics",
    "bill_number": "FILE-001",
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
```

Object with `bills` array:

```json
{
  "bills": [
    {
      "carrier_name": "Safexpress Logistics",
      "bill_number": "FILE-001",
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
}
```

#### CSV File Format

Header row must match schema names:

```csv
carrier_name,bill_number,bill_date,lane,billed_weight_kg,rate_per_kg,billing_unit,base_charge,fuel_surcharge,gst_amount,total_amount
Safexpress Logistics,CSV-001,2025-02-15,DEL-BLR,850,15,kg,12750,1020,2479,16249
```

Test upload:

```bash
curl -X POST http://10.247.4.136:8010/api/v1/freight-bills/upload \
  -F "file=@bills.json"
```

or:

```bash
curl -X POST http://10.247.4.136:8010/api/v1/freight-bills/upload \
  -F "file=@bills.csv"
```

### 6. Get Freight Bill Details

Endpoint:

```txt
GET /api/v1/freight-bills/{freight_bill_id}
```

Test:

```bash
curl http://10.247.4.136:8010/api/v1/freight-bills/<freight_bill_id>
```

Expected response sections:
- `freight_bill`
- `validation`
- `workflow_state`
- `audit_trail`

### 7. Review Queue

Endpoint:

```txt
GET /api/v1/review-queue
```

Query params:
- `status=pending|reviewed`
- `priority=high|medium|low`

Tests:

```bash
curl "http://10.247.4.136:8010/api/v1/review-queue?status=pending"
```

```bash
curl "http://10.247.4.136:8010/api/v1/review-queue?status=pending&priority=high"
```

### 8. Submit Human Review

Endpoint:

```txt
POST /api/v1/review/{freight_bill_id}
```

Input schema:

```json
{
  "decision": "approve",
  "reviewer_id": "ops_user_1",
  "reviewer_name": "optional string",
  "notes": "optional string",
  "adjusted_amount": 100.5,
  "override_reason": "optional string",
  "modifications": {
    "rate_per_kg": 14.5
  }
}
```

Allowed `decision` values:
- `approve`
- `reject`
- `dispute`
- `modify`
- `request_info`

Test:

```bash
curl -X POST http://10.247.4.136:8010/api/v1/review/<freight_bill_id> \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "approve",
    "reviewer_id": "ops_user_1",
    "reviewer_name": "Nitin",
    "notes": "Validated and approved"
  }'
```

## UI Testing

## 1. Dashboard

Open:

```txt
http://10.247.4.136:4000
```

Check:
- summary cards load
- counts render without errors
- navigation links work

## 2. Add Bills Page

Open:

```txt
http://10.247.4.136:4000/add-bills
```

Check:
- page loads
- three tabs are visible:
  - `Manual Entry`
  - `Paste JSON`
  - `Upload File`

### Manual Entry UI Test

Steps:
1. Open `Manual Entry`
2. Fill:
   - Carrier Name
   - Bill Number
   - Bill Date
   - Lane
   - Billed Weight
   - Rate per kg
   - Base Charge
   - Fuel Surcharge
   - GST Amount
   - Total Amount
3. Click `Submit Bill`

Expected:
- success banner appears, or
- error banner appears with validation/rejection message

### Paste JSON UI Test

Steps:
1. Open `Paste JSON`
2. Paste one bill object or an array
3. Click `Import JSON Bills`

Expected:
- import summary banner
- import results table

### Upload File UI Test

Steps:
1. Open `Upload File`
2. Select a `.json` or `.csv`
3. Click `Upload and Import`

Expected:
- import summary banner
- import results table

## 3. Review Queue UI Test

Open:

```txt
http://10.247.4.136:4000/review-queue
```

Check:
- queue list loads
- filter buttons work
- pending items appear if bills were routed for review

## Suggested End-to-End Test Flow

1. Run `make up`
2. Open the UI
3. Submit one clean bill from `/add-bills`
4. Verify it appears through `GET /api/v1/freight-bills/{id}`
5. Submit a second bill with suspicious values
6. Check `GET /api/v1/review-queue?status=pending`
7. Submit a review decision with `POST /api/v1/review/{freight_bill_id}`
8. Check `GET /metrics/summary`

## Common Failure Cases to Test

- duplicate `bill_number` for same carrier
- invalid `lane` format
- missing required numeric fields
- negative amounts
- invalid JSON upload
- invalid CSV header names
- unsupported file extension

## Notes

- API docs are also available at [http://10.247.4.136:8010/docs](http://10.247.4.136:8010/docs)
- The upload endpoint parses only structured `.json` and `.csv`
- UI submission and API submission both end up in the same backend workflow
