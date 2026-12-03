"""People and access: invitations and password resets, with the two cross-tenant lookups their links need.

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TENANT_TABLES = ["invitation", "password_reset"]


def upgrade() -> None:
    op.execute("""
    -- An invitation is an 'invited' app_user plus its role assignment and this row, which holds the hash of
    -- the link's secret. Accepting sets the password and activates the person.
    create table invitation (
      id           uuid not null default gen_random_uuid() primary key,
      tenant_id    uuid not null references tenant on delete cascade,
      user_id      uuid not null,
      token_hash   bytea not null unique,
      invited_by   uuid,
      created_at   timestamptz not null default now(),
      expires_at   timestamptz not null,
      accepted_at  timestamptz,
      revoked_at   timestamptz,
      foreign key (tenant_id, user_id) references app_user (tenant_id, id) on delete cascade
    );
    create index invitation_user on invitation (tenant_id, user_id);

    create table password_reset (
      token_hash  bytea primary key,
      tenant_id   uuid not null references tenant on delete cascade,
      user_id     uuid not null,
      created_by  uuid,
      created_at  timestamptz not null default now(),
      expires_at  timestamptz not null,
      used_at     timestamptz,
      foreign key (tenant_id, user_id) references app_user (tenant_id, id) on delete cascade
    );
    """)
    for table in TENANT_TABLES:
        op.execute(f"""
        alter table {table} enable row level security;
        alter table {table} force row level security;
        create policy tenant_rows on {table} to kairo_app
          using (tenant_id = (select kairo_current_tenant()))
          with check (tenant_id = (select kairo_current_tenant()));
        create policy tenant_isolation on {table} as restrictive to kairo_app
          using (tenant_id = (select kairo_current_tenant()))
          with check (tenant_id = (select kairo_current_tenant()));
        """)
    op.execute("""
    -- The link's secret is the only thing the visitor has; these return the tenant so the rest runs scoped.
    create function kairo_invitation_resolve(p_token_hash bytea)
      returns table (tenant_id uuid, invitation_id uuid, user_id uuid, email text, name text, company text,
                     expires_at timestamptz, accepted_at timestamptz, revoked_at timestamptz)
      language sql stable security definer set search_path = public, pg_temp
      as $$
        select i.tenant_id, i.id, u.id, u.email, u.name, coalesce(b.display_name, t.name), i.expires_at,
               i.accepted_at, i.revoked_at
          from invitation i
          join app_user u on u.id = i.user_id
          join tenant t on t.id = i.tenant_id and t.status = 'active'
          left join branding b on b.tenant_id = t.id
         where i.token_hash = p_token_hash
      $$;

    create function kairo_reset_resolve(p_token_hash bytea)
      returns table (tenant_id uuid, user_id uuid, email text, company text, expires_at timestamptz,
                     used_at timestamptz)
      language sql stable security definer set search_path = public, pg_temp
      as $$
        select r.tenant_id, r.user_id, u.email, coalesce(b.display_name, t.name), r.expires_at, r.used_at
          from password_reset r
          join app_user u on u.id = r.user_id and u.status = 'active'
          join tenant t on t.id = r.tenant_id and t.status = 'active'
          left join branding b on b.tenant_id = t.id
         where r.token_hash = p_token_hash
      $$;

    -- Forgotten password: every active account with this email, password or not (sample people have none).
    create function kairo_reset_candidates(p_email text)
      returns table (tenant_id uuid, user_id uuid)
      language sql stable security definer set search_path = public, pg_temp
      as $$
        select u.tenant_id, u.id from app_user u join tenant t on t.id = u.tenant_id and t.status = 'active'
         where lower(u.email) = lower(p_email) and u.status = 'active'
      $$;

    revoke all on function kairo_invitation_resolve(bytea), kairo_reset_resolve(bytea), kairo_reset_candidates(text)
      from public;
    grant execute on function kairo_invitation_resolve(bytea), kairo_reset_resolve(bytea), kairo_reset_candidates(text)
      to kairo_app;
    grant select, insert, update, delete on invitation, password_reset to kairo_app;
    """)


def downgrade() -> None:
    op.execute("""
    drop function if exists kairo_invitation_resolve(bytea), kairo_reset_resolve(bytea), kairo_reset_candidates(text);
    drop table password_reset, invitation;
    """)
