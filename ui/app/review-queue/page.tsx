'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { api } from '@/lib/api'

interface ReviewQueueItem {
  id: string
  freight_bill_id: string
  bill_number: string
  carrier_name: string
  lane: string
  total_amount: number
  priority: string
  review_reason: string
  confidence_score: number
  queued_at: string
}

export default function ReviewQueue() {
  const [items, setItems] = useState<ReviewQueueItem[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<string>('all')

  useEffect(() => {
    loadQueue()
  }, [])

  const loadQueue = async () => {
    try {
      const data = await api.getReviewQueue()
      setItems(data)
    } catch (error) {
      console.error('Failed to load review queue:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredItems = items.filter(item => {
    if (filter === 'all') return true
    return item.priority === filter
  })

  if (loading) {
    return <div className="text-center py-12">Loading review queue...</div>
  }

  return (
    <div>
      <div className="flex justify-between items-center mb-8">
        <h1 className="text-3xl font-bold">Review Queue</h1>
        <div className="flex gap-2">
          <button
            onClick={() => setFilter('all')}
            className={`px-4 py-2 rounded ${filter === 'all' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
          >
            All ({items.length})
          </button>
          <button
            onClick={() => setFilter('high')}
            className={`px-4 py-2 rounded ${filter === 'high' ? 'bg-red-600 text-white' : 'bg-gray-200'}`}
          >
            High
          </button>
          <button
            onClick={() => setFilter('medium')}
            className={`px-4 py-2 rounded ${filter === 'medium' ? 'bg-yellow-600 text-white' : 'bg-gray-200'}`}
          >
            Medium
          </button>
          <button
            onClick={() => setFilter('low')}
            className={`px-4 py-2 rounded ${filter === 'low' ? 'bg-blue-600 text-white' : 'bg-gray-200'}`}
          >
            Low
          </button>
        </div>
      </div>

      {filteredItems.length === 0 ? (
        <div className="bg-white rounded-lg shadow p-12 text-center">
          <p className="text-gray-600">No items in review queue</p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredItems.map((item) => (
            <Link
              key={item.id}
              href={`/freight-bill/${item.freight_bill_id}`}
              className="block bg-white rounded-lg shadow hover:shadow-lg transition p-6"
            >
              <div className="flex justify-between items-start">
                <div className="flex-1">
                  <div className="flex items-center gap-3 mb-2">
                    <h3 className="text-lg font-semibold">{item.bill_number}</h3>
                    <PriorityBadge priority={item.priority} />
                  </div>
                  <div className="grid grid-cols-2 gap-4 text-sm text-gray-600">
                    <div>
                      <span className="font-medium">Carrier:</span> {item.carrier_name}
                    </div>
                    <div>
                      <span className="font-medium">Lane:</span> {item.lane}
                    </div>
                    <div>
                      <span className="font-medium">Amount:</span> ₹{item.total_amount.toLocaleString()}
                    </div>
                    <div>
                      <span className="font-medium">Confidence:</span>{' '}
                      <span className={getConfidenceColor(item.confidence_score)}>
                        {(item.confidence_score * 100).toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <div className="mt-3 text-sm text-gray-700">
                    <span className="font-medium">Reason:</span> {item.review_reason}
                  </div>
                </div>
                <div className="text-right text-sm text-gray-500">
                  {new Date(item.queued_at).toLocaleString()}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

function PriorityBadge({ priority }: { priority: string }) {
  const colors = {
    high: 'bg-red-100 text-red-800',
    medium: 'bg-yellow-100 text-yellow-800',
    low: 'bg-blue-100 text-blue-800',
  }

  return (
    <span className={`px-2 py-1 rounded text-xs font-medium ${colors[priority as keyof typeof colors]}`}>
      {priority.toUpperCase()}
    </span>
  )
}

function getConfidenceColor(score: number): string {
  if (score >= 0.85) return 'text-green-600 font-semibold'
  if (score >= 0.60) return 'text-yellow-600 font-semibold'
  return 'text-red-600 font-semibold'
}
