import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useEffect, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, type Schemas, api, call } from '../api/client'
import { refreshSession } from '../api/session'
import { Button, InlineAlert, TextField } from '../ui'
import { AuthLayout } from './AuthLayout'
import s from './auth.module.css'

// Mirrors kairo.tenancy.domain.suggest_slug so the suggestion matches what the server would accept.
function suggestSlug(name: string): string {
  const slug = name.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 40).replace(/-+$/, '')
  return slug.length >= 3 || slug.length === 0 ? slug : `${slug}-co`
}

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return v
}

export function SignUp() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [form, setForm] = useState({ company_name: '', slug: '', name: '', email: '', password: '' })
  const [slugEdited, setSlugEdited] = useState(false)
  const set = (field: keyof typeof form) => (value: string) => setForm((f) => ({ ...f, [field]: value }))

  const slug = slugEdited ? form.slug : suggestSlug(form.company_name)
  const debouncedSlug = useDebounced(slug, 300)
  const slugCheck = useQuery({
    queryKey: ['slug-check', debouncedSlug],
    queryFn: () => call(api.GET('/api/v1/auth/slug-check', { params: { query: { slug: debouncedSlug } } })),
    enabled: debouncedSlug.length >= 3,
    staleTime: 30_000,
  })
  const slugStatus = debouncedSlug === slug ? slugCheck.data : undefined

  const signUp = useMutation({
    mutationFn: (body: Schemas['SignUpIn']) => call(api.POST('/api/v1/auth/signup', { body })),
    onSuccess: async () => {
      await refreshSession(queryClient)
      await navigate({ to: '/p/$slug', params: { slug: 'overview' }, replace: true })
    },
  })
  const error = signUp.error instanceof ApiError ? signUp.error : null

  const submit = (e: FormEvent) => {
    e.preventDefault()
    signUp.mutate({ ...form, slug })
  }

  const slugError = slugStatus && !slugStatus.available ? slugStatus.problem ?? 'That ID is taken.' : undefined
  return (
    <AuthLayout>
      <Form onSubmit={submit} className={s.stack} validationErrors={error?.fieldErrors}>
        <div className={s.heading}>
          <h1 className={s.title}>Create your company</h1>
          <p className={s.lead}>You'll be its owner. You can invite your team once it's set up.</p>
        </div>
        {error && Object.keys(error.fieldErrors).length === 0 && <InlineAlert tone="error">{error.message}</InlineAlert>}
        <TextField label="Company name" name="company_name" autoComplete="organization" value={form.company_name}
          onChange={set('company_name')} isRequired maxLength={80} autoFocus />
        <TextField
          label="Company ID"
          name="slug"
          value={slug}
          onChange={(v) => { setSlugEdited(true); set('slug')(v.toLowerCase()) }}
          isRequired
          maxLength={40}
          validate={(v) => (v.length > 0 && v.length < 3 ? 'Use at least 3 characters.' : null)}
          isInvalid={slugError ? true : undefined}
          errorMessage={slugError}
          description={slugStatus?.available
            ? <span className={s.available}>Available. Used in invitation links; it can't be changed later.</span>
            : 'Lowercase letters, numbers and hyphens. Used in invitation links; it can\'t be changed later.'}
        />
        <TextField label="Your name" name="name" autoComplete="name" value={form.name} onChange={set('name')}
          isRequired maxLength={80} />
        <TextField label="Work email" name="email" type="email" autoComplete="email" value={form.email}
          onChange={set('email')} isRequired />
        <TextField label="Password" name="password" type="password" autoComplete="new-password" value={form.password}
          onChange={set('password')} isRequired
          validate={(v) => (v.length > 0 && v.length < 10 ? 'Use at least 10 characters.' : null)}
          description="At least 10 characters. Don't use your email or company name." />
        <div className={s.actions}>
          <Button type="submit" variant="primary" fullWidth isPending={signUp.isPending}>
            Create company
          </Button>
        </div>
        <p className={s.alt}>
          Already use Kairo? <Link to="/">Sign in</Link>
        </p>
      </Form>
    </AuthLayout>
  )
}
