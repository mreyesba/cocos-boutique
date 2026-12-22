import BackendStatus from './BackendStatus.tsx'

// Placeholder landing page — replace once the store's UX is decided.
export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center gap-4 p-8">
      <h1 className="text-4xl font-bold text-gray-900">Cocos Boutique</h1>
      <p className="text-gray-600">Scaffolding is up. The storefront is coming soon.</p>
      <BackendStatus />
    </main>
  )
}
