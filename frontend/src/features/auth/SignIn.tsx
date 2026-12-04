import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { type FormEvent, useState } from 'react'
import { Form } from 'react-aria-components'

import { ApiError, type Schemas, api, call } from '../../api/client'
import { refreshSession } from '../../api/session'
import { Button, ChoiceGroup, InlineAlert, TextField } from '../../ui'
import { AuthLayout } from './AuthLayout'
import s from './auth.module.css'

type Company = Schemas['CompanyOut']

export function SignIn() {
  const navigate = useNavigate()
  const search = useSearch({ from: '/' })
  const queryClient = useQueryClient()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [companies, setCompanies] = useState<Company[] | null>(null)
  const [company, setCompany] = useState<string>('')

  const login = useMutation({
    mutationFn: (body: Schemas['LogInIn']) => call(api.POST('/api/v1/auth/login', { body })),
    onSuccess: async (result) => {
      if (result.status === 'choose_company') {
        setCompanies(result.companies ?? [])
        setCompany(result.companies?.[0]?.slug ?? '')
        return
      }
      await refreshSession(queryClient)
      if (search.next) await navigate({ href: search.next, replace: true })
      else await navigate({ to: '/p/$slug', params: { slug: 'overview' }, replace: true })
    },
  })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    login.mutate({ email, password, company: companies ? company : undefined })
  }

  const error = login.error instanceof ApiError ? login.error : null

  if (companies) {
    return (
      <AuthLayout>
        <Form onSubmit={submit} className={s.stack}>
          <div className={s.heading}>
            <h1 className={s.title}>Choose a company</h1>
            <p className={s.lead}>{email} has an account in more than one company.</p>
          </div>
          {error && <InlineAlert tone="error">{error.message}</InlineAlert>}
          <ChoiceGroup
            label="Company"
            value={company}
            onChange={setCompany}
            choices={companies.map((c) => ({ value: c.slug, title: c.name }))}
          />
          <div className={s.actions}>
            <Button type="submit" variant="primary" fullWidth isPending={login.isPending}>
              Continue
            </Button>
            <Button variant="quiet" fullWidth onPress={() => { setCompanies(null); setPassword(''); login.reset() }}>
              Use a different account
            </Button>
          </div>
        </Form>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout>
      <Form onSubmit={submit} className={s.stack}>
        <div className={s.heading}>
          <h1 className={s.title}>Sign in</h1>
        </div>
        {error && <InlineAlert tone="error">{error.message}</InlineAlert>}
        <TextField label="Email" type="email" name="email" autoComplete="username" value={email} onChange={setEmail}
          isRequired autoFocus />
        <TextField label="Password" type="password" name="password" autoComplete="current-password" value={password}
          onChange={setPassword} isRequired />
        <div className={s.actions}>
          <Button type="submit" variant="primary" fullWidth isPending={login.isPending}>
            Sign in
          </Button>
        </div>
        <p className={s.alt}>
          <Link to="/reset">Forgot your password?</Link>
        </p>
        <p className={s.alt}>
          New to Kairo? <Link to="/signup">Create a company</Link>
        </p>
      </Form>
    </AuthLayout>
  )
}
