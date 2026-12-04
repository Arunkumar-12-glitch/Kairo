import { Link } from '@tanstack/react-router'

import { FieldHeader } from '../ui'

export function NotFound() {
  return (
    <FieldHeader
      title="This page doesn't exist"
      description={<>It may have been deleted, or you may not have access to it. <Link to="/" style={{ color: 'inherit' }}>Go to Kairo</Link></>}
    />
  )
}
