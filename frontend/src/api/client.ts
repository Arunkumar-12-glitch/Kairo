// Typed API client generated from the backend's OpenAPI document (npm run api:types).
import createClient from 'openapi-fetch'

import type { components, paths } from './schema'

export type Schemas = components['schemas']

export const api = createClient<paths>({ baseUrl: '', credentials: 'same-origin' })

/** An RFC 9457 problem document from the API, with field errors keyed by field name. */
export class ApiError extends Error {
  readonly status: number
  readonly title: string
  readonly fieldErrors: Record<string, string>

  constructor(status: number, body: unknown) {
    const doc = (body ?? {}) as { title?: string; detail?: string; errors?: { field: string; message: string }[] }
    super(doc.detail ?? 'The server could not complete the request. Try again.')
    this.status = status
    this.title = doc.title ?? 'Request failed'
    this.fieldErrors = Object.fromEntries((doc.errors ?? []).map((e) => [e.field, e.message]))
  }
}

export const NETWORK_ERROR = 'Kairo could not be reached. Check your connection and try again.'

/** Resolves to the data or throws ApiError, so callers handle one error type. */
export async function call<T>(request: Promise<{ data?: T; error?: unknown; response: Response }>): Promise<T> {
  let result: Awaited<typeof request>
  try {
    result = await request
  } catch {
    throw new ApiError(0, { detail: NETWORK_ERROR })
  }
  if (!result.response.ok) throw new ApiError(result.response.status, result.error)
  return result.data as T
}
