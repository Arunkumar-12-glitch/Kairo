import type { ErrorComponentProps } from '@tanstack/react-router'

import { ApiError } from '../api/client'
import { Button, InlineAlert } from '../ui'

export function ErrorScreen({ error, reset }: ErrorComponentProps) {
  const message = error instanceof ApiError ? error.message : 'This screen could not be shown. Reload to try again.'
  return (
    <div style={{ maxWidth: 560, margin: '15vh auto', padding: '0 20px', display: 'grid', gap: 16 }}>
      <InlineAlert tone="error" title="Kairo couldn't load this screen">{message}</InlineAlert>
      <div>
        <Button variant="secondary" onPress={reset}>Try again</Button>
      </div>
    </div>
  )
}
