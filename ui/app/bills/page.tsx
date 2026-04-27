'use client'

import { Suspense, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { api, FreightBillListItem } from '@/lib/api'

const FILTERS = ['all', 'approved', 'disputed', 'awaiting_review']

export default function BillsPage() {
  return (
    <Suspense fallback={<div className="py-12 text-center text-gray-500">Loading bills...</div>}>
      <BillsPageContent />
    </Suspense>
  )
}

function BillsPageContent() {
  const searchParams = useSearchParams()
  const initial = searchParams.get('status') || 'all'
  const [selectedStatus, setSelectedStatus] = useState(initial)
  const [bills, setBills] = useState<FreightBillListItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setSelectedStatus(initial)
  }, [initial])

  useEffect(() => {
    loadBills(selectedStatus)
  }, [selectedStatus])

  const loadBills = async (status: string) => {
    setLoading(true)
    try {
      const data = await api.getBills(status)
      setBills(data)
    } catch (error) {
      console.error('Failed to load freight bills:', error)
      setBills([])
    } finally {
      setLoading(false)
    }
  }

  const title = useMemo(() => {
    if (selectedStatus === 'all') return 'All Freight Bills'
    return `${selectedStatus.replace(/_/g, ' ')} Bills`
  }, [selectedStatus])

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-3xl font-bold">{title}</h1>
          <p className="mt-2 text-sm text-gray-600">Open any bill to see the decision reason, evidence, and audit trail.</p>
        </div>
        <Link href="/add-bills" className="inline-flex items-center justify-center rounded-lg bg-blue-600 px-5 py-3 font-medium text-white shadow-sm transition hover:bg-blue-700">
          Add Bills
        </Link>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((status) => {
          const active = selectedStatus === status
          return (
            <button
              key={status}
              type="button"
              onClick={() => setSelectedStatus(status)}
              className={`rounded-full px-4 py-2 text-sm font-medium transition ${active ? 'bg-blue-600 text-white' : 'bg-white text-slate-700 border border-slate-300 hover:bg-slate-50'}`}
            >
              {status.replace(/_/g, ' ')}
            </button>
          )
        })}
      </div>

      <div className="bg-white rounded-lg shadow overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-gray-500">Loading bills...</div>
        ) : bills.length === 0 ? (
          <div className="p-8 text-center text-gray-500">No bills found for this filter.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead className="bg-slate-50 text-left text-slate-600 border-b">
                <tr>
                  <th className="px-6 py-4">Bill</th>
                  <th className="px-6 py-4">Carrier</th>
                  <th className="px-6 py-4">Status</th>
                  <th className="px-6 py-4">Confidence</th>
                  <th className="px-6 py-4">Reason</th>
                </tr>
              </thead>
              <tbody>
                {bills.map((bill) => (
                  <tr key={bill.id} className="border-b hover:bg-slate-50">
                    <td className="px-6 py-4 align-top">
                      <Link href={`/freight-bill/${bill.id}`} className="font-semibold text-blue-700 hover:text-blue-900">
                        {bill.bill_number}
                      </Link>
                      <div className="text-xs text-gray-500 mt-1">{bill.bill_date} · {bill.lane}</div>
                    </td>
                    <td className="px-6 py-4 align-top text-slate-700">{bill.carrier_name}</td>
                    <td className="px-6 py-4 align-top"><StatusBadge status={bill.current_status} /></td>
                    <td className="px-6 py-4 align-top text-slate-700">{formatConfidence(bill.overall_confidence_score)}</td>
                    <td className="px-6 py-4 align-top text-slate-600 max-w-lg">{bill.status_reason || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase()
  const classes =
    normalized === 'approved'
      ? 'bg-green-100 text-green-800'
      : normalized === 'disputed'
      ? 'bg-red-100 text-red-800'
      : normalized === 'awaiting_review'
      ? 'bg-yellow-100 text-yellow-800'
      : 'bg-slate-100 text-slate-800'

  return <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${classes}`}>{normalized.replace(/_/g, ' ')}</span>
}

function formatConfidence(value?: number | string | null) {
  if (value === null || value === undefined || value === '') return '—'
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return '—'
  return `${(numeric * 100).toFixed(1)}%`
}
