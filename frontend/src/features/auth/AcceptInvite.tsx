import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, getRouteApi, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, api, call } from '../../api/client'
import { refreshSession } from '../../api/session'
import { Button, InlineAlert, Skeleton, TextField } from '../../ui'
import { AuthLayout } from './AuthLayout'
import s from './auth.module.css'

const route = getRouteApi('/invite/$token')

export function AcceptInvite() {
  const { token } = route.useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const info = useQuery({
    queryKey: ['invitation', token],
    queryFn: () => call(api.GET('/api/v1/auth/invitations/{token}', { params: { path: { token } } })),
    retry: false,
  })
  const [name, setName] = useState<string | null>(null)
  const [password, setPassword] = useState('')
  const accept = useMutation({
    mutationFn: () => call(api.POST('/api/v1/auth/invitations/{token}/accept', { params: { path: { token } },
      body: { name: name ?? info.data?.name ?? '', password } })),
    onSuccess: async () => {
      await refreshSession(queryClient)
      await navigate({ to: '/p/$slug', params: { slug: 'overview' }, replace: true })
    },
  })
  const error = accept.error instanceof ApiError ? accept.error : null
  const submit = (e: FormEvent) => { e.preventDefault(); accept.mutate() }

  if (info.error) {
    return (
      <AuthLayout>
        <div className={s.stack}>
          <div className={s.heading}><h1 className={s.title}>This link doesn't work</h1></div>
          <InlineAlert tone="error">{info.error instanceof ApiError ? info.error.message : 'Kairo could not be reached.'}</InlineAlert>
          <p className={s.alt}><Link to="/">Go to sign in</Link></p>
        </div>
      </AuthLayout>
    )
  }
  const d = info.data
  return (
    <AuthLayout>
      {!d ? <Skeleton height={240} /> : d.state !== 'open' ? (
        <div className={s.stack}>
          <div className={s.heading}>
            <h1 className={s.title}>{d.state === 'accepted' ? 'Already accepted' : 'This invitation has expired'}</h1>
            <p className={s.lead}>{d.state === 'accepted'
              ? `You've already joined ${d.company}. Sign in with ${d.email}.`
              : `Ask your admin at ${d.company} for a new link.`}</p>
          </div>
          <p className={s.alt}><Link to="/">Go to sign in</Link></p>
        </div>
      ) : (
        <Form onSubmit={submit} className={s.stack} validationErrors={error?.fieldErrors}>
          <div className={s.heading}>
            <h1 className={s.title}>Join {d.company}</h1>
            <p className={s.lead}>You were invited as {d.email}. Choose a password to finish.</p>
          </div>
          {error && Object.keys(error.fieldErrors).length === 0 && <InlineAlert tone="error">{error.message}</InlineAlert>}
          <TextField label="Your name" name="name" autoComplete="name" value={name ?? d.name} onChange={setName} isRequired maxLength={80} />
          <TextField label="Password" name="password" type="password" autoComplete="new-password" value={password}
            onChange={setPassword} isRequired autoFocus
            validate={(v) => (v.length > 0 && v.length < 10 ? 'Use at least 10 characters.' : null)}
            description="At least 10 characters. Don't use your email or company name." />
          <div className={s.actions}>
            <Button type="submit" variant="primary" fullWidth isPending={accept.isPending}>Join {d.company}</Button>
          </div>
        </Form>
      )}
    </AuthLayout>
  )
}
