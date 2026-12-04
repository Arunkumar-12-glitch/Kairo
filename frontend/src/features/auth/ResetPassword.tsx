import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, getRouteApi, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, api, call } from '../../api/client'
import { refreshSession } from '../../api/session'
import { Button, InlineAlert, Skeleton, TextField } from '../../ui'
import { AuthLayout } from './AuthLayout'
import s from './auth.module.css'

/** /reset: ask for a link. The answer is the same whether or not the email has an account. */
export function ForgotPassword() {
  const [email, setEmail] = useState('')
  const ask = useMutation({ mutationFn: () => call(api.POST('/api/v1/auth/password-reset', { body: { email } })) })
  const submit = (e: FormEvent) => { e.preventDefault(); ask.mutate() }
  return (
    <AuthLayout>
      {ask.isSuccess ? (
        <div className={s.stack}>
          <div className={s.heading}>
            <h1 className={s.title}>Check with your admin</h1>
            <p className={s.lead}>If {email} has an account, a reset link has been created for it. Your company admin
              can also create one for you from the People screen.</p>
          </div>
          <p className={s.alt}><Link to="/">Back to sign in</Link></p>
        </div>
      ) : (
        <Form onSubmit={submit} className={s.stack}>
          <div className={s.heading}>
            <h1 className={s.title}>Reset your password</h1>
            <p className={s.lead}>Enter the email you sign in with.</p>
          </div>
          {ask.error instanceof ApiError && <InlineAlert tone="error">{ask.error.message}</InlineAlert>}
          <TextField label="Email" type="email" autoComplete="username" value={email} onChange={setEmail} isRequired autoFocus />
          <div className={s.actions}>
            <Button type="submit" variant="primary" fullWidth isPending={ask.isPending}>Request a reset link</Button>
          </div>
          <p className={s.alt}><Link to="/">Back to sign in</Link></p>
        </Form>
      )}
    </AuthLayout>
  )
}

const route = getRouteApi('/reset/$token')

export function ResetPassword() {
  const { token } = route.useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const info = useQuery({
    queryKey: ['reset', token],
    queryFn: () => call(api.GET('/api/v1/auth/password-reset/{token}', { params: { path: { token } } })),
    retry: false,
  })
  const [password, setPassword] = useState('')
  const reset = useMutation({
    mutationFn: () => call(api.POST('/api/v1/auth/password-reset/{token}', { params: { path: { token } }, body: { password } })),
    onSuccess: async () => {
      await refreshSession(queryClient)
      await navigate({ to: '/p/$slug', params: { slug: 'overview' }, replace: true })
    },
  })
  const error = reset.error instanceof ApiError ? reset.error : null
  const submit = (e: FormEvent) => { e.preventDefault(); reset.mutate() }
  return (
    <AuthLayout>
      {info.error ? (
        <div className={s.stack}>
          <div className={s.heading}><h1 className={s.title}>This link doesn't work</h1></div>
          <InlineAlert tone="error">{info.error instanceof ApiError ? info.error.message : 'Kairo could not be reached.'}</InlineAlert>
          <p className={s.alt}><Link to="/reset">Request a new link</Link></p>
        </div>
      ) : !info.data ? <Skeleton height={200} /> : (
        <Form onSubmit={submit} className={s.stack} validationErrors={error?.fieldErrors}>
          <div className={s.heading}>
            <h1 className={s.title}>Choose a new password</h1>
            <p className={s.lead}>For {info.data.email} at {info.data.company}. You'll be signed out everywhere else.</p>
          </div>
          {error && Object.keys(error.fieldErrors).length === 0 && <InlineAlert tone="error">{error.message}</InlineAlert>}
          <TextField label="New password" name="password" type="password" autoComplete="new-password" value={password}
            onChange={setPassword} isRequired autoFocus
            validate={(v) => (v.length > 0 && v.length < 10 ? 'Use at least 10 characters.' : null)}
            description="At least 10 characters. Don't use your email or company name." />
          <div className={s.actions}>
            <Button type="submit" variant="primary" fullWidth isPending={reset.isPending}>Save and sign in</Button>
          </div>
        </Form>
      )}
    </AuthLayout>
  )
}
