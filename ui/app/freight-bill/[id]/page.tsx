'use client'

import { useEffect, useMemo, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { api } from '@/lib/api'

interface FreightBillDetail {
  freight_bill: any
  validation: any
  workflow_state: any
  audit_trail: any[]
  review_status: any
  status_reason?: string | null
}

export default function FreightBillDetailPage() {
  const params = useParams()
  const router = useRouter()
  const billId = params.id as string

  const [bill, setBill] = useState<FreightBillDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [showReviewForm, setShowReviewForm] = useState(false)
  const [reviewDecision, setReviewDecision] = useState<'approve' | 'dispute' | 'modify'>('approve')
  const [reviewNotes, setReviewNotes] = useState('')
  const [modifications, setModifications] = useState<Record<string, any>>({})
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    loadBill()
  }, [billId])

  const loadBill = async () => {
    try {
      const data = await api.getFreightBill(billId)
      setBill(data)
    } catch (error) {
      console.error('Failed to load freight bill:', error)
    } finally {
      setLoading(false)
    }
  }

  const handleSubmitReview = async () => {
    if (!bill) return

    setSubmitting(true)
    try {
      await api.submitReview(billId, {
        decision: reviewDecision,
        reviewer_id: 'reviewer_001',
        reviewer_name: 'Operations Reviewer',
        notes: reviewNotes,
        modifications: reviewDecision === 'modify' ? modifications : undefined,
      })

      alert('Review submitted successfully!')
      router.push('/review-queue')
    } catch (error) {
      console.error('Failed to submit review:', error)
      alert('Failed to submit review')
    } finally {
      setSubmitting(false)
    }
  }

  const confidence = Number(bill?.validation?.overall_confidence_score || 0)
  const confidenceBreakdown = useMemo(() => {
    const raw = bill?.validation?.confidence_breakdown || {}
    return Object.entries(raw).filter(([, value]) => typeof value === 'number')
  }, [bill])

  if (loading) {
    return <div className="text-center py-12">Loading freight bill...</div>
  }

  if (!bill) {
    return <div className="text-center py-12 text-red-600">Freight bill not found</div>
  }

  const validation = bill.validation || {}
  const workflowState = bill.workflow_state || {}
  const reviewStatus = bill.review_status || {}
  const decisionReason = bill.status_reason || workflowState.decision_reason || reviewStatus.review_reason

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="mb-6">
        <button onClick={() => router.back()} className="text-blue-600 hover:underline mb-4">
          ← Back
        </button>
        <h1 className="text-3xl font-bold">Freight Bill: {bill.freight_bill.bill_number}</h1>
        <p className="mt-2 text-sm text-gray-600">Open evidence, confidence, and audit history for this bill.</p>
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <h2 className="text-xl font-semibold mb-2">Bill Information</h2>
            <p className="text-sm text-gray-600">Current status and submitted bill values.</p>
          </div>
          <StatusBadge status={bill.freight_bill.current_status} />
        </div>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mt-6">
          <InfoItem label="Carrier" value={bill.freight_bill.carrier_name_raw} />
          <InfoItem label="Bill Number" value={bill.freight_bill.bill_number} />
          <InfoItem label="Lane" value={bill.freight_bill.lane} />
          <InfoItem label="Bill Date" value={bill.freight_bill.bill_date} />
          <InfoItem label="Weight (kg)" value={formatNumber(bill.freight_bill.billed_weight_kg)} />
          <InfoItem label="Rate (₹/kg)" value={formatCurrency(bill.freight_bill.rate_per_kg)} />
          <InfoItem label="Base Charge" value={formatCurrency(bill.freight_bill.base_charge)} />
          <InfoItem label="Fuel Surcharge" value={formatCurrency(bill.freight_bill.fuel_surcharge)} />
          <InfoItem label="GST" value={formatCurrency(bill.freight_bill.gst_amount)} />
          <InfoItem label="Total Amount" value={formatCurrency(bill.freight_bill.total_amount)} className="font-bold" />
          <InfoItem label="Status" value={humanizeStatus(bill.freight_bill.current_status)} className="capitalize" />
        </div>
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">Decision Summary</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <SummaryCard title="Why this status?" value={decisionReason || 'No explicit decision reason captured.'} />
          <SummaryCard title="Review Reason" value={reviewStatus.review_reason || 'Not in manual review queue.'} />
          <SummaryCard title="Matched Carrier" value={validation.matched_carrier_id || 'No carrier matched'} />
          <SummaryCard title="Matched Contract" value={validation.matched_contract_id || 'No contract matched'} />
          <SummaryCard title="Matched Shipment" value={validation.matched_shipment_id || 'No shipment matched'} />
          <SummaryCard title="Matched BOL" value={validation.matched_bol_id || 'No BOL matched'} />
        </div>
        {(validation.validation_errors?.length || validation.validation_warnings?.length) ? (
          <div className="grid gap-4 mt-6 md:grid-cols-2">
            <ListBlock title="Validation Errors" tone="red" items={validation.validation_errors || []} emptyText="No validation errors" />
            <ListBlock title="Validation Warnings" tone="yellow" items={validation.validation_warnings || []} emptyText="No validation warnings" />
          </div>
        ) : null}
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">Confidence Score</h2>
        <div className="mb-4">
          <div className="flex justify-between mb-2">
            <span className="font-medium">Overall Confidence</span>
            <span className={`font-bold ${getConfidenceColor(confidence)}`}>
              {formatPercent(confidence)}
            </span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-4">
            <div
              className={`h-4 rounded-full ${getConfidenceBarColor(confidence)}`}
              style={{ width: `${Math.max(0, Math.min(confidence * 100, 100))}%` }}
            />
          </div>
        </div>

        {confidenceBreakdown.length > 0 ? (
          <div className="grid grid-cols-2 md:grid-cols-3 gap-3 text-sm">
            {confidenceBreakdown.map(([key, value]) => (
              <div key={key} className="bg-gray-50 p-3 rounded">
                <div className="text-gray-600 capitalize">{key.replace(/_/g, ' ')}</div>
                <div className="font-semibold">{formatPercent(Number(value))}</div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-sm text-gray-500">No confidence breakdown available.</p>
        )}
      </div>

      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">Validation Results</h2>

        <EvidenceBlock title="Carrier Match" tone="blue" evidence={validation.carrier_match_evidence} />
        <EvidenceBlock title="Contract Match" tone="purple" evidence={validation.contract_match_evidence} />
        <EvidenceBlock title="Shipment Match" tone="indigo" evidence={validation.shipment_match_evidence} />
        <EvidenceBlock title="Weight Validation" tone="green" evidence={validation.weight_validation_evidence} />
        <EvidenceBlock title="Rate Validation" tone="yellow" evidence={validation.rate_validation_evidence} />
        {validation.duplicate_detected ? <EvidenceBlock title="Duplicate Detection" tone="red" evidence={validation.duplicate_evidence} /> : null}
      </div>

      {bill.freight_bill.current_status === 'awaiting_review' && (
        <div className="bg-white rounded-lg shadow p-6 mb-6">
          <h2 className="text-xl font-semibold mb-4">Submit Review</h2>

          {!showReviewForm ? (
            <button onClick={() => setShowReviewForm(true)} className="bg-blue-600 text-white px-6 py-3 rounded hover:bg-blue-700">
              Review This Bill
            </button>
          ) : (
            <div>
              <div className="mb-4">
                <label className="block font-medium mb-2">Decision</label>
                <div className="flex gap-4">
                  <label className="flex items-center">
                    <input type="radio" value="approve" checked={reviewDecision === 'approve'} onChange={(e) => setReviewDecision(e.target.value as any)} className="mr-2" />
                    Approve
                  </label>
                  <label className="flex items-center">
                    <input type="radio" value="dispute" checked={reviewDecision === 'dispute'} onChange={(e) => setReviewDecision(e.target.value as any)} className="mr-2" />
                    Dispute
                  </label>
                  <label className="flex items-center">
                    <input type="radio" value="modify" checked={reviewDecision === 'modify'} onChange={(e) => setReviewDecision(e.target.value as any)} className="mr-2" />
                    Modify
                  </label>
                </div>
              </div>

              {reviewDecision === 'modify' && (
                <div className="mb-4 p-4 bg-gray-50 rounded">
                  <h3 className="font-semibold mb-3">Modify Values</h3>
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium mb-1">Rate per kg (₹)</label>
                      <input
                        type="number"
                        step="0.01"
                        placeholder={String(bill.freight_bill.rate_per_kg)}
                        onChange={(e) => setModifications({ ...modifications, rate_per_kg: parseFloat(e.target.value) })}
                        className="w-full border rounded px-3 py-2"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium mb-1">Fuel Surcharge (₹)</label>
                      <input
                        type="number"
                        step="0.01"
                        placeholder={String(bill.freight_bill.fuel_surcharge)}
                        onChange={(e) => setModifications({ ...modifications, fuel_surcharge: parseFloat(e.target.value) })}
                        className="w-full border rounded px-3 py-2"
                      />
                    </div>
                  </div>
                </div>
              )}

              <div className="mb-4">
                <label className="block font-medium mb-2">Notes</label>
                <textarea value={reviewNotes} onChange={(e) => setReviewNotes(e.target.value)} className="w-full border rounded px-3 py-2 h-24" placeholder="Add review notes..." />
              </div>

              <div className="flex gap-4">
                <button onClick={handleSubmitReview} disabled={submitting} className="bg-green-600 text-white px-6 py-3 rounded hover:bg-green-700 disabled:opacity-50">
                  {submitting ? 'Submitting...' : 'Submit Review'}
                </button>
                <button onClick={() => setShowReviewForm(false)} className="bg-gray-300 px-6 py-3 rounded hover:bg-gray-400">
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {bill.audit_trail && bill.audit_trail.length > 0 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-xl font-semibold mb-4">Audit Trail</h2>
          <div className="space-y-2">
            {bill.audit_trail.map((event: any, index: number) => (
              <div key={index} className="rounded-lg border border-slate-200 px-4 py-3">
                <div className="flex flex-col gap-1 md:flex-row md:items-center md:justify-between">
                  <div>
                    <div className="font-medium">{event.event_type}</div>
                    <div className="text-xs text-gray-500">{event.actor}</div>
                  </div>
                  <span className="text-xs text-gray-500">{new Date(event.timestamp).toLocaleString()}</span>
                </div>
                {event.data ? <pre className="mt-3 text-xs overflow-auto rounded bg-slate-50 p-3">{JSON.stringify(event.data, null, 2)}</pre> : null}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function InfoItem({ label, value, className = '' }: { label: string; value: any; className?: string }) {
  return (
    <div>
      <div className="text-sm text-gray-600">{label}</div>
      <div className={`font-medium ${className}`}>{value ?? '—'}</div>
    </div>
  )
}

function SummaryCard({ title, value }: { title: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
      <div className="text-sm text-slate-500">{title}</div>
      <div className="mt-2 font-medium text-slate-900">{value}</div>
    </div>
  )
}

function ListBlock({ title, tone, items, emptyText }: { title: string; tone: 'red' | 'yellow'; items: string[]; emptyText: string }) {
  const theme = tone === 'red' ? 'border-red-200 bg-red-50 text-red-800' : 'border-yellow-200 bg-yellow-50 text-yellow-800'
  return (
    <div className={`rounded-lg border p-4 ${theme}`}>
      <div className="font-semibold mb-2">{title}</div>
      {items.length > 0 ? (
        <ul className="list-disc pl-5 space-y-1 text-sm">
          {items.map((item, idx) => <li key={idx}>{item}</li>)}
        </ul>
      ) : (
        <p className="text-sm">{emptyText}</p>
      )}
    </div>
  )
}

function EvidenceBlock({ title, tone, evidence }: { title: string; tone: 'blue' | 'purple' | 'indigo' | 'green' | 'yellow' | 'red'; evidence: any }) {
  if (!evidence) return null
  const tones: Record<string, string> = {
    blue: 'bg-blue-50',
    purple: 'bg-purple-50',
    indigo: 'bg-indigo-50',
    green: 'bg-green-50',
    yellow: 'bg-yellow-50',
    red: 'bg-red-50 border border-red-200',
  }

  return (
    <div className={`mb-4 p-4 rounded ${tones[tone]}`}>
      <h3 className="font-semibold mb-2">{title}</h3>
      <pre className="text-sm overflow-auto whitespace-pre-wrap">{JSON.stringify(evidence, null, 2)}</pre>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase()
  const classes = normalized === 'approved'
    ? 'bg-green-100 text-green-800'
    : normalized === 'disputed'
    ? 'bg-red-100 text-red-800'
    : normalized === 'awaiting_review'
    ? 'bg-yellow-100 text-yellow-800'
    : 'bg-slate-100 text-slate-800'

  return <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${classes}`}>{humanizeStatus(normalized)}</span>
}

function getConfidenceColor(score: number): string {
  if (score >= 0.85) return 'text-green-600'
  if (score >= 0.60) return 'text-yellow-600'
  return 'text-red-600'
}

function getConfidenceBarColor(score: number): string {
  if (score >= 0.85) return 'bg-green-500'
  if (score >= 0.60) return 'bg-yellow-500'
  return 'bg-red-500'
}

function humanizeStatus(status: string) {
  return status.replace(/_/g, ' ')
}

function formatCurrency(value: any) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return '—'
  return `₹${numeric.toFixed(2)}`
}

function formatNumber(value: any) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return '—'
  return numeric.toFixed(2)
}

function formatPercent(value: number) {
  if (!Number.isFinite(value)) return '—'
  return `${(value * 100).toFixed(1)}%`
}
