import type { ReactNode } from 'react'

/** Pages without a session: login and the MCP sign-in. */
export default function PublicFrame({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col">
      <header className="bg-sidebar px-4 py-3">
        <span className="font-heading text-xl font-semibold text-sidebar-accent-foreground">Cocos Boutique</span>
      </header>
      <main className="mx-auto w-full max-w-sm px-4 py-10">{children}</main>
    </div>
  )
}
