'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { api, FreightBillListItem } from '@/lib/api'

interface MetricsSummary {
  freight_bills: {
    total: number
    by_status: Record<string, number>
  }
  review_queue: {
    pending: number
    completed: number
    by_priority: Record<string, number>
  }
  automation: {
    rate: number
    auto_approved: number
    auto_disputed: number
    needs_review: number
  }
}

export default function Dashboard() {
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null)
  const [recentBills, setRecentBills] = useState<FreightBillListItem[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadData()
  }, [])

  const loadData = async () => {
    try {
      const [metricsData, billsData] = await Promise.all([
        api.getMetrics(),
        api.getBills(),
      ])
      setMetrics(metricsData)
      setRecentBills((billsData || []).slice(0, 8))
    } catch (error) {
      console.error('Failed to load dashboard data:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return <div className="text-center py-12">Loading dashboard...</div>
  }

  if (!metrics) {
    return <div className="text-center py-12 text-red-600">Failed to load metrics</div>
  }

  return (
    <div>
      <div className="flex flex-col gap-4 mb-8 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="text-3xl font-bold">Dashboard</h1>
          <p className="mt-2 text-sm text-gray-600">
            Monitor intake, automation outcomes, and manual review pressure.
          </p>
        </div>
        <div className="flex gap-3">
          <Link
            href="/bills"
            className="inline-flex items-center justify-center rounded-lg border border-slate-300 bg-white px-5 py-3 font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
          >
            View All Bills
          </Link>
          <Link
            href="/add-bills"
            className="inline-flex items-center justify-center rounded-lg bg-blue-600 px-5 py-3 font-medium text-white shadow-sm transition hover:bg-blue-700"
          >
            Add Bills
          </Link>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        <Card
          title="Total Bills"
          value={metrics.freight_bills.total}
          subtitle="All freight bills"
          color="blue"
          link="/bills"
        />
        <Card
          title="Pending Reviews"
          value={metrics.review_queue.pending}
          subtitle="Awaiting human review"
          color="yellow"
          link="/review-queue"
        />
        <Card
          title="Approved"
          value={metrics.automation.auto_approved}
          subtitle={`${(metrics.automation.rate * 100).toFixed(1)}% automation rate`}
          color="green"
          link="/bills?status=approved"
        />
        <Card
          title="Disputed"
          value={metrics.automation.auto_disputed}
          subtitle="Rejected bills"
          color="red"
          link="/bills?status=disputed"
        />
      </div>

      <div className="bg-white rounded-lg shadow p-6 mb-8">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold">Bills by Status</h2>
          <Link href="/bills" className="text-sm font-medium text-blue-600 hover:text-blue-800">
            Open bill browser →
          </Link>
        </div>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {Object.entries(metrics.freight_bills.by_status).map(([status, count]) => (
            <Link
              key={status}
              href={`/bills?status=${encodeURIComponent(status)}`}
              className="text-center p-4 bg-gray-50 rounded hover:bg-gray-100 transition"
            >
              <div className="text-2xl font-bold text-gray-900">{count}</div>
              <div className="text-sm text-gray-600 capitalize">{status.replace(/_/g, ' ')}</div>
            </Link>
          ))}
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[1.25fr_0.75fr]">
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xl font-semibold">Recent Bills</h2>
            <Link href="/bills" className="text-sm font-medium text-blue-600 hover:text-blue-800">
              View all
            </Link>
          </div>
          {recentBills.length === 0 ? (
            <p className="text-sm text-gray-500">No bills available yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead className="text-left text-gray-500 border-b">
                  <tr>
                    <th className="py-3 pr-4">Bill</th>
                    <th className="py-3 pr-4">Carrier</th>
                    <th className="py-3 pr-4">Status</th>
                    <th className="py-3 pr-4">Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {recentBills.map((bill) => (
                    <tr key={bill.id} className="border-b last:border-b-0 hover:bg-slate-50">
                      <td className="py-3 pr-4 align-top">
                        <Link href={`/freight-bill/${bill.id}`} className="font-semibold text-blue-700 hover:text-blue-900">
                          {bill.bill_number}
                        </Link>
                        <div className="text-xs text-gray-500">{bill.lane}</div>
                      </td>
                      <td className="py-3 pr-4 align-top text-gray-700">{bill.carrier_name}</td>
                      <td className="py-3 pr-4 align-top">
                        <StatusBadge status={bill.current_status} />
                      </td>
                      <td className="py-3 pr-4 align-top text-gray-600 max-w-sm">
                        {bill.status_reason || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {metrics.review_queue.pending > 0 && (
          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4">Review Queue by Priority</h2>
            <div className="grid grid-cols-3 gap-4">
              <div className="text-center p-4 bg-red-50 rounded">
                <div className="text-2xl font-bold text-red-600">
                  {metrics.review_queue.by_priority.high || 0}
                </div>
                <div className="text-sm text-red-700">High Priority</div>
              </div>
              <div className="text-center p-4 bg-yellow-50 rounded">
                <div className="text-2xl font-bold text-yellow-600">
                  {metrics.review_queue.by_priority.medium || 0}
                </div>
                <div className="text-sm text-yellow-700">Medium Priority</div>
              </div>
              <div className="text-center p-4 bg-blue-50 rounded">
                <div className="text-2xl font-bold text-blue-600">
                  {metrics.review_queue.by_priority.low || 0}
                </div>
                <div className="text-sm text-blue-700">Low Priority</div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

function Card({
  title,
  value,
  subtitle,
  color,
  link,
}: {
  title: string
  value: number
  subtitle: string
  color: 'blue' | 'green' | 'yellow' | 'red'
  link?: string
}) {
  const colorClasses = {
    blue: 'bg-blue-50 border-blue-200',
    green: 'bg-green-50 border-green-200',
    yellow: 'bg-yellow-50 border-yellow-200',
    red: 'bg-red-50 border-red-200',
  }

  const content = (
    <div className={`rounded-lg border-2 p-6 ${colorClasses[color]}`}>
      <h3 className="text-sm font-medium text-gray-600 mb-2">{title}</h3>
      <div className="text-3xl font-bold text-gray-900 mb-1">{value}</div>
      <p className="text-sm text-gray-600">{subtitle}</p>
    </div>
  )

  if (link) {
    return <Link href={link}>{content}</Link>
  }

  return content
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
