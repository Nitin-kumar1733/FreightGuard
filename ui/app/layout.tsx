import type { Metadata } from 'next'
import './globals.css'
import Link from 'next/link'

export const metadata: Metadata = {
  title: 'FreightGuard - Review Dashboard',
  description: 'Freight bill review and validation system',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body>
        <div className="min-h-screen flex flex-col">
          <header className="bg-blue-600 text-white shadow-md">
            <div className="container mx-auto px-4 py-4">
              <div className="flex items-center justify-between">
                <Link href="/" className="text-2xl font-bold">
                  FreightGuard
                </Link>
                <nav className="flex gap-6">
                  <Link href="/" className="hover:underline">
                    Dashboard
                  </Link>
                  <Link href="/bills" className="hover:underline">
                    Bills
                  </Link>
                  <Link href="/add-bills" className="hover:underline">
                    Add Bills
                  </Link>
                  <Link href="/review-queue" className="hover:underline">
                    Review Queue
                  </Link>
                </nav>
              </div>
            </div>
          </header>

          <main className="flex-1 container mx-auto px-4 py-8">
            {children}
          </main>

          <footer className="bg-gray-800 text-white py-4">
            <div className="container mx-auto px-4 text-center text-sm">
              FreightGuard v1.0.0 - Freight Bill Review System
            </div>
          </footer>
        </div>
      </body>
    </html>
  )
}
