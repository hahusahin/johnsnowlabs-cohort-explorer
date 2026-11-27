export function ErrorMessage({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : 'Something went wrong'
  return (
    <div className="alert" role="alert">
      {message}
    </div>
  )
}

export function Loading({ what }: { what: string }) {
  return <p className="muted">Loading {what}…</p>
}
