import type { Metadata, Viewport } from 'next'
import '@fontsource/ibm-plex-sans/latin-400.css'
import '@fontsource/ibm-plex-sans/latin-500.css'
import '@fontsource/ibm-plex-sans/latin-600.css'
import '@fontsource/ibm-plex-sans/latin-700.css'
import './globals.css'
import './nectars.css'
import './overview.css'
import './analytics.css'
import './graphs.css'
import './events.css'
import './profiles.css'
import './phone.css'
import './gathering.css'
import './monitor.css'
import './commands.css'

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#0d0e10',
}

export const metadata: Metadata = {
  title: 'Dashboard',
  applicationName: 'Dashboard',
  other: { 'mobile-web-app-capable': 'yes', 'apple-mobile-web-app-capable': 'yes' },
  manifest: '/manifest.json',
  appleWebApp: { capable: true, title: 'Dashboard', statusBarStyle: 'black-translucent' },
  formatDetection: { telephone: false },
  icons: { icon: '/dashboard.png?v=white1', apple: { url: '/apple-touch-icon.png?v=white1', sizes: '180x180', type: 'image/png' } },
  description: 'Your Bee Swarm macro telemetry workspace.',
}
export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body><div className="status-bar-base" aria-hidden="true"/>{children}</body>
    </html>
  )
}
