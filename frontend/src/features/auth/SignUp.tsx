import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from '@tanstack/react-router'
import { type FormEvent, useEffect, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, type Schemas, api, call } from '../../api/client'
import { refreshSession } from '../../api/session'
import { Button, ChoiceGroup, InlineAlert, TextField } from '../../ui'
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
  const [step, setStep] = useState<1 | 2>(1)
  const [start, setStart] = useState<'sample' | 'empty'>('sample')
  const [scenario, setScenario] = useState<'retail' | 'saas' | 'manufacturing'>('retail')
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
    // Field errors belong to the first step's fields: go back so they are visible.
    onError: (e) => { if (e instanceof ApiError && Object.keys(e.fieldErrors).length) setStep(1) },
  })
  const error = signUp.error instanceof ApiError ? signUp.error : null

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (step === 1) { setStep(2); return }
    signUp.mutate({ ...form, slug, start, scenario })
  }

  const slugError = slugStatus && !slugStatus.available ? slugStatus.problem ?? 'That ID is taken.' : undefined
  return (
    <AuthLayout>
      <Form onSubmit={submit} className={s.stack} validationErrors={error?.fieldErrors}>
        <div className={s.heading}>
          <h1 className={s.title}>{step === 1 ? 'Create your company' : `Set up ${form.company_name || 'your company'}`}</h1>
          <p className={s.lead}>{step === 1
            ? "You'll be its owner. You can invite your team once it's set up."
            : 'You can switch to your own data later; a sample company is kept apart from it.'}</p>
        </div>
        {error && Object.keys(error.fieldErrors).length === 0 && <InlineAlert tone="error">{error.message}</InlineAlert>}
        {step === 2 ? (
          <>
            <ChoiceGroup label="How do you want to start?" value={start} onChange={(v) => setStart(v as 'sample' | 'empty')}
              choices={[
                { value: 'sample', title: 'With a sample company',
                  detail: 'Simulated departments, people and live data, so you can see Kairo find and trace a problem in minutes. You control its clock.' },
                { value: 'empty', title: 'Empty',
                  detail: 'Just your company. Add departments, data and people yourself.' },
              ]} />
            {start === 'sample' && (
              <ChoiceGroup label="Which kind of business?" value={scenario}
                onChange={(v) => setScenario(v as 'retail' | 'saas' | 'manufacturing')}
                choices={[
                  { value: 'retail', title: 'Online retail', detail: 'Marketing, web, fulfilment, customer care and finance.' },
                  { value: 'saas', title: 'Software as a service', detail: 'Marketing, product, engineering, customer success and finance.' },
                  { value: 'manufacturing', title: 'Manufacturing', detail: 'Procurement, production lines, operations, sales and finance.' },
                ]} />
            )}
            <div className={s.actions}>
              <Button type="submit" variant="primary" fullWidth isPending={signUp.isPending}>Create company</Button>
              <Button variant="quiet" fullWidth onPress={() => setStep(1)} isDisabled={signUp.isPending}>Back</Button>
            </div>
          </>
        ) : (<>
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
          <Button type="submit" variant="primary" fullWidth>Continue</Button>
        </div>
        </>)}
        <p className={s.alt}>
          Already use Kairo? <Link to="/">Sign in</Link>
        </p>
      </Form>
    </AuthLayout>
  )
}
