/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || '/backend',
  },
  async rewrites() {
    const internalApiUrl = process.env.INTERNAL_API_URL || 'http://app:8000'

    return [
      {
        source: '/backend/:path*',
        destination: `${internalApiUrl}/:path*`,
      },
    ]
  },
}

module.exports = nextConfig
