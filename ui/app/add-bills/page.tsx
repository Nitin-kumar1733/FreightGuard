'use client'

import { ChangeEvent, FormEvent, useMemo, useState } from 'react'
import Link from 'next/link'
import { api, type FreightBillPayload, type ImportResponse } from '@/lib/api'

type IntakeMode = 'manual' | 'json' | 'file'

const defaultManualForm = {
  carrier_id: '',
  carrier_name: '',
  bill_number: '',
  bill_date: '',
  shipment_reference: '',
  lane: '',
  billed_weight_kg: '',
  rate_per_kg: '',
  billing_unit: 'kg',
  base_charge: '',
  fuel_surcharge: '',
  gst_amount: '',
  total_amount: '',
}

const sampleJson = `[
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
]`

export default function AddBillsPage() {
  const [mode, setMode] = useState<IntakeMode>('manual')
  const [manualForm, setManualForm] = useState(defaultManualForm)
  const [jsonInput, setJsonInput] = useState(sampleJson)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [importResult, setImportResult] = useState<ImportResponse | null>(null)

  const tabs: { id: IntakeMode; label: string; description: string }[] = useMemo(
    () => [
      { id: 'manual', label: 'Manual Entry', description: 'Add one freight bill from a form.' },
      { id: 'json', label: 'Paste JSON', description: 'Submit one or many bills from JSON.' },
      { id: 'file', label: 'Upload File', description: 'Upload a .json or .csv bill file.' },
    ],
    []
  )

  const resetFeedback = () => {
    setError(null)
    setSuccessMessage(null)
    setImportResult(null)
  }

  const handleManualChange = (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = event.target
    setManualForm((current) => ({
      ...current,
      [name]: value,
    }))
  }

  const buildManualPayload = (): FreightBillPayload => ({
    carrier_id: manualForm.carrier_id || undefined,
    carrier_name: manualForm.carrier_name,
    bill_number: manualForm.bill_number,
    bill_date: manualForm.bill_date,
    shipment_reference: manualForm.shipment_reference || undefined,
    lane: manualForm.lane,
    billed_weight_kg: Number(manualForm.billed_weight_kg),
    rate_per_kg: Number(manualForm.rate_per_kg),
    billing_unit: manualForm.billing_unit,
    base_charge: Number(manualForm.base_charge),
    fuel_surcharge: Number(manualForm.fuel_surcharge),
    gst_amount: Number(manualForm.gst_amount),
    total_amount: Number(manualForm.total_amount),
  })

  const handleManualSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    resetFeedback()
    setBusy(true)

    try {
      const result = await api.submitBill(buildManualPayload())
      setSuccessMessage(`Bill ${result.bill_number} submitted with status ${result.current_status}.`)
      setManualForm(defaultManualForm)
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Failed to submit bill')
    } finally {
      setBusy(false)
    }
  }

  const handleJsonSubmit = async () => {
    resetFeedback()
    setBusy(true)

    try {
      const parsed = JSON.parse(jsonInput)
      const bills = Array.isArray(parsed) ? parsed : Array.isArray(parsed?.bills) ? parsed.bills : [parsed]
      const result = await api.importBills(bills)
      setImportResult(result)
      setSuccessMessage(`Imported ${result.submitted_count} bill(s); ${result.failed_count} failed.`)
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Failed to import JSON bills')
    } finally {
      setBusy(false)
    }
  }

  const handleFileSelect = (event: ChangeEvent<HTMLInputElement>) => {
    setSelectedFile(event.target.files?.[0] || null)
  }

  const handleFileSubmit = async () => {
    if (!selectedFile) {
      setError('Choose a .json or .csv file first.')
      return
    }

    resetFeedback()
    setBusy(true)

    try {
      const result = await api.uploadBillsFile(selectedFile)
      setImportResult(result)
      setSuccessMessage(`Imported ${result.submitted_count} bill(s); ${result.failed_count} failed.`)
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Failed to upload bill file')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-8">
      <section className="rounded-3xl bg-gradient-to-r from-slate-900 via-blue-900 to-cyan-800 px-8 py-10 text-white shadow-xl">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-2xl">
            <p className="mb-3 text-sm font-semibold uppercase tracking-[0.24em] text-cyan-200">
              Freight Intake
            </p>
            <h1 className="text-4xl font-bold tracking-tight">Add freight bills without leaving the dashboard.</h1>
            <p className="mt-3 text-sm text-blue-100">
              Use the form for one-off entries, paste JSON for structured batches, or upload a `.json` / `.csv` file
              from ops.
            </p>
          </div>
          <div className="rounded-2xl border border-white/15 bg-white/10 p-4 text-sm text-blue-50 backdrop-blur">
            <div className="font-semibold">Backend endpoints</div>
            <div className="mt-2 space-y-1 font-mono text-xs text-cyan-100">
              <div><code>POST /api/v1/freight-bills</code></div>
              <div><code>POST /api/v1/freight-bills/import</code></div>
              <div><code>POST /api/v1/freight-bills/upload</code></div>
            </div>
          </div>
        </div>
      </section>

      <section className="grid gap-4 lg:grid-cols-3">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => {
              setMode(tab.id)
              resetFeedback()
            }}
            className={`rounded-2xl border p-5 text-left transition ${
              mode === tab.id
                ? 'border-blue-600 bg-blue-600 text-white shadow-lg'
                : 'border-slate-200 bg-white text-slate-900 shadow-sm hover:border-blue-300'
            }`}
          >
            <div className="text-base font-semibold">{tab.label}</div>
            <div className={`mt-2 text-sm ${mode === tab.id ? 'text-blue-50' : 'text-slate-600'}`}>
              {tab.description}
            </div>
          </button>
        ))}
      </section>

      {error && (
        <div className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700">{error}</div>
      )}

      {successMessage && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50 px-5 py-4 text-sm text-emerald-700">
          {successMessage}
        </div>
      )}

      {mode === 'manual' && (
        <section className="rounded-3xl bg-white p-8 shadow-sm">
          <div className="mb-6">
            <h2 className="text-2xl font-semibold text-slate-900">Manual Bill Entry</h2>
            <p className="mt-2 text-sm text-slate-600">
              Submit a single freight bill directly to the processing workflow.
            </p>
          </div>

          <form className="grid gap-5 md:grid-cols-2 xl:grid-cols-3" onSubmit={handleManualSubmit}>
            <Input label="Carrier Name" name="carrier_name" value={manualForm.carrier_name} onChange={handleManualChange} required />
            <Input label="Carrier ID" name="carrier_id" value={manualForm.carrier_id} onChange={handleManualChange} />
            <Input label="Bill Number" name="bill_number" value={manualForm.bill_number} onChange={handleManualChange} required />
            <Input label="Bill Date" name="bill_date" type="date" value={manualForm.bill_date} onChange={handleManualChange} required />
            <Input label="Shipment Reference" name="shipment_reference" value={manualForm.shipment_reference} onChange={handleManualChange} />
            <Input label="Lane" name="lane" value={manualForm.lane} onChange={handleManualChange} placeholder="DEL-BLR" required />
            <Input label="Billed Weight (kg)" name="billed_weight_kg" type="number" step="0.01" value={manualForm.billed_weight_kg} onChange={handleManualChange} required />
            <Input label="Rate per kg" name="rate_per_kg" type="number" step="0.01" value={manualForm.rate_per_kg} onChange={handleManualChange} required />
            <div className="flex flex-col gap-2">
              <label className="text-sm font-medium text-slate-700">Billing Unit</label>
              <select
                name="billing_unit"
                value={manualForm.billing_unit}
                onChange={handleManualChange}
                className="rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 outline-none ring-0 transition focus:border-blue-500"
              >
                <option value="kg">kg</option>
                <option value="FTL">FTL</option>
                <option value="unit">unit</option>
              </select>
            </div>
            <Input label="Base Charge" name="base_charge" type="number" step="0.01" value={manualForm.base_charge} onChange={handleManualChange} required />
            <Input label="Fuel Surcharge" name="fuel_surcharge" type="number" step="0.01" value={manualForm.fuel_surcharge} onChange={handleManualChange} required />
            <Input label="GST Amount" name="gst_amount" type="number" step="0.01" value={manualForm.gst_amount} onChange={handleManualChange} required />
            <Input label="Total Amount" name="total_amount" type="number" step="0.01" value={manualForm.total_amount} onChange={handleManualChange} required />

            <div className="md:col-span-2 xl:col-span-3 flex flex-wrap items-center gap-4 pt-2">
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-blue-300"
              >
                {busy ? 'Submitting...' : 'Submit Bill'}
              </button>
              <Link href="/" className="text-sm font-medium text-blue-700 hover:text-blue-900">
                Return to dashboard
              </Link>
            </div>
          </form>
        </section>
      )}

      {mode === 'json' && (
        <section className="grid gap-6 xl:grid-cols-[1.15fr_0.85fr]">
          <div className="rounded-3xl bg-white p-8 shadow-sm">
            <div className="mb-4">
              <h2 className="text-2xl font-semibold text-slate-900">Paste JSON Bills</h2>
              <p className="mt-2 text-sm text-slate-600">
                Accepts one bill object, an array of bill objects, or an object with a <code>bills</code> array.
              </p>
            </div>
            <textarea
              value={jsonInput}
              onChange={(event) => setJsonInput(event.target.value)}
              className="min-h-[420px] w-full rounded-2xl border border-slate-300 bg-slate-950 px-5 py-4 font-mono text-sm text-cyan-100 outline-none transition focus:border-cyan-400"
              spellCheck={false}
            />
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={handleJsonSubmit}
                disabled={busy}
                className="rounded-xl bg-cyan-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-cyan-700 disabled:cursor-not-allowed disabled:bg-cyan-300"
              >
                {busy ? 'Importing...' : 'Import JSON Bills'}
              </button>
              <button
                type="button"
                onClick={() => setJsonInput(sampleJson)}
                className="rounded-xl border border-slate-300 px-5 py-3 text-sm font-medium text-slate-700 transition hover:border-slate-400"
              >
                Reset Example
              </button>
            </div>
          </div>

          <FormatGuide />
        </section>
      )}

      {mode === 'file' && (
        <section className="grid gap-6 xl:grid-cols-[0.95fr_1.05fr]">
          <div className="rounded-3xl bg-white p-8 shadow-sm">
            <div className="mb-4">
              <h2 className="text-2xl font-semibold text-slate-900">Upload Bill File</h2>
              <p className="mt-2 text-sm text-slate-600">
                Upload a `.json` file with one or many bills, or a `.csv` file with column headers matching the bill schema.
              </p>
            </div>

            <label className="flex min-h-[220px] cursor-pointer flex-col items-center justify-center rounded-3xl border-2 border-dashed border-slate-300 bg-slate-50 px-8 py-10 text-center transition hover:border-blue-400 hover:bg-blue-50">
              <span className="text-lg font-semibold text-slate-900">
                {selectedFile ? selectedFile.name : 'Choose a .json or .csv file'}
              </span>
              <span className="mt-3 max-w-sm text-sm text-slate-600">
                Files are processed server-side through `/api/v1/freight-bills/upload`.
              </span>
              <input
                type="file"
                accept=".json,.csv,application/json,text/csv"
                className="hidden"
                onChange={handleFileSelect}
              />
            </label>

            <div className="mt-5 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={handleFileSubmit}
                disabled={busy || !selectedFile}
                className="rounded-xl bg-slate-900 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400"
              >
                {busy ? 'Uploading...' : 'Upload and Import'}
              </button>
              {selectedFile && (
                <button
                  type="button"
                  onClick={() => setSelectedFile(null)}
                  className="rounded-xl border border-slate-300 px-5 py-3 text-sm font-medium text-slate-700 transition hover:border-slate-400"
                >
                  Clear File
                </button>
              )}
            </div>
          </div>

          <div className="rounded-3xl bg-slate-900 p-8 text-slate-100 shadow-sm">
            <h3 className="text-xl font-semibold">CSV header example</h3>
            <p className="mt-2 text-sm text-slate-300">
              The CSV importer uses the header row directly. Keep the field names aligned to the API schema.
            </p>
            <pre className="mt-5 overflow-x-auto rounded-2xl bg-slate-950 p-5 text-xs text-cyan-200">
{`carrier_name,bill_number,bill_date,lane,billed_weight_kg,rate_per_kg,billing_unit,base_charge,fuel_surcharge,gst_amount,total_amount
Safexpress Logistics,SFX/2025/00234,2025-02-15,DEL-BLR,850,15,kg,12750,1020,2479,16249`}
            </pre>
          </div>
        </section>
      )}

      {importResult && (
        <section className="rounded-3xl bg-white p-8 shadow-sm">
          <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
            <div>
              <h2 className="text-2xl font-semibold text-slate-900">Import Results</h2>
              <p className="mt-2 text-sm text-slate-600">
                {importResult.submitted_count} succeeded, {importResult.failed_count} failed.
              </p>
            </div>
          </div>

          <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-slate-600">
                <tr>
                  <th className="px-4 py-3 font-medium">Bill Number</th>
                  <th className="px-4 py-3 font-medium">Result</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 bg-white">
                {importResult.results.map((result) => (
                  <tr key={`${result.bill_number}-${result.freight_bill_id || result.error}`}>
                    <td className="px-4 py-3 font-medium text-slate-900">{result.bill_number}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${
                          result.success ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {result.success ? 'Accepted' : 'Failed'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-700">{result.status || '-'}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {result.error ? (
                        result.error
                      ) : result.freight_bill_id ? (
                        <span className="font-mono text-xs text-slate-700">{result.freight_bill_id}</span>
                      ) : (
                        '-'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}

function FormatGuide() {
  return (
    <div className="rounded-3xl bg-amber-50 p-8 shadow-sm ring-1 ring-amber-200">
      <h3 className="text-xl font-semibold text-slate-900">JSON rules</h3>
      <ul className="mt-4 space-y-3 text-sm text-slate-700">
        <li>Use ISO dates, for example <code>2025-02-15</code>.</li>
        <li>Numeric amounts can be integers or decimals.</li>
        <li><code>lane</code> should stay in <code>ORIGIN-DESTINATION</code> format, for example <code>DEL-BLR</code>.</li>
        <li><code>billing_unit</code> defaults to <code>kg</code> if you omit it.</li>
        <li>The importer accepts either one object or a batch array.</li>
      </ul>
    </div>
  )
}

function Input({
  label,
  name,
  value,
  onChange,
  required,
  type = 'text',
  step,
  placeholder,
}: {
  label: string
  name: string
  value: string
  onChange: (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) => void
  required?: boolean
  type?: string
  step?: string
  placeholder?: string
}) {
  return (
    <div className="flex flex-col gap-2">
      <label className="text-sm font-medium text-slate-700">{label}</label>
      <input
        name={name}
        type={type}
        step={step}
        value={value}
        onChange={onChange}
        required={required}
        placeholder={placeholder}
        className="rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 outline-none transition focus:border-blue-500"
      />
    </div>
  )
}
