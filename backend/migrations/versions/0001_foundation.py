"""Foundation: tenants, people, sessions, org units, roles, audit; tenant isolation by forced RLS.

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Tables holding one tenant's rows. Each gets forced RLS keyed on kairo_current_tenant().
TENANT_TABLES = ["tenant_limits", "app_user", "user_session", "branding", "org_unit", "role_assignment", "audit_entry"]
# Tables mixing built-in rows (tenant_id null, readable by all) with tenant rows.
SHARED_TABLES = ["role", "role_permission"]

# Snapshot of the built-in roles at this revision. tests/test_schema.py asserts it equals kairo.access.domain,
# so a catalog change in code without a migration fails CI.
CATALOG = [
    "org.view", "members.manage", "roles.manage", "branding.manage", "sources.manage", "metrics.view",
    "metrics.manage", "links.decide", "problems.view", "problems.act", "pages.view", "pages.edit",
    "pages.publish", "pages.manage_defaults", "models.manage", "audit.view", "audit.export",
    "support.approve", "sandbox.control",
]
BUILTIN_ROLES = {
    "owner": ("Owner", "Full control of the company, including its owners.", CATALOG),
    "admin": ("Admin", "Manages people, roles, data, branding and settings.", CATALOG),
    "manager": ("Manager", "Sees and acts on problems in their departments, confirms connections, edits pages.",
                ["org.view", "metrics.view", "problems.view", "problems.act", "links.decide",
                 "pages.view", "pages.edit", "pages.publish"]),
    "analyst": ("Analyst", "Explores data in their departments, builds pages and connects models.",
                ["org.view", "metrics.view", "metrics.manage", "problems.view", "pages.view", "pages.edit",
                 "pages.publish", "models.manage"]),
    "viewer": ("Viewer", "Sees metrics, problems and pages in their departments.",
               ["org.view", "metrics.view", "problems.view", "pages.view"]),
}


def upgrade() -> None:
    op.execute("""
    do $$ begin
      if not exists (select 1 from pg_roles where rolname = 'kairo_app') then
        raise exception 'role kairo_app is missing: run `kairo db bootstrap` first';
      end if;
    end $$;

    create function kairo_current_tenant() returns uuid
      language sql stable parallel safe
      as $$ select nullif(current_setting('kairo.tenant_id', true), '')::uuid $$;

    -- control plane ---------------------------------------------------------------------------------
    create table tenant (
      id          uuid primary key default gen_random_uuid(),
      slug        text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$'),
      name        text not null check (length(btrim(name)) between 1 and 80),
      status      text not null default 'active' check (status in ('active', 'suspended', 'deleting')),
      plan        text not null default 'standard',
      mode        text not null check (mode in ('live', 'sandbox')),
      time_zone   text not null default 'UTC',
      currency    text not null default 'USD' check (currency ~ '^[A-Z]{3}$'),
      created_at  timestamptz not null default now()
    );
    create table tenant_limits (
      tenant_id             uuid primary key references tenant on delete cascade,
      max_members           int not null default 250,
      max_metrics           int not null default 500,
      max_pages             int not null default 100,
      max_readings_per_day  int not null default 2000000
    );

    -- identity --------------------------------------------------------------------------------------
    create table app_user (
      id            uuid not null default gen_random_uuid() primary key,
      tenant_id     uuid not null references tenant on delete cascade,
      email         text not null check (email ~ '^[^@\\s]+@[^@\\s]+$' and length(email) <= 254),
      name          text not null check (length(btrim(name)) between 1 and 80),
      title         text check (length(title) <= 80),
      status        text not null default 'active' check (status in ('invited', 'active', 'disabled')),
      password_hash text,
      created_at    timestamptz not null default now(),
      last_seen_at  timestamptz,
      unique (tenant_id, id)
    );
    create unique index app_user_tenant_email on app_user (tenant_id, lower(email));
    create index app_user_email on app_user (lower(email));

    create table user_session (
      token_hash       bytea primary key,
      tenant_id        uuid not null references tenant on delete cascade,
      user_id          uuid not null,
      view_as_user_id  uuid,
      created_at       timestamptz not null default now(),
      last_used_at     timestamptz not null default now(),
      expires_at       timestamptz not null,
      ip               text,
      user_agent       text,
      foreign key (tenant_id, user_id) references app_user (tenant_id, id) on delete cascade,
      foreign key (tenant_id, view_as_user_id) references app_user (tenant_id, id) on delete cascade
    );
    create index user_session_user on user_session (tenant_id, user_id);

    -- tenancy ---------------------------------------------------------------------------------------
    create table branding (
      tenant_id     uuid primary key references tenant on delete cascade,
      display_name  text not null check (length(btrim(display_name)) between 1 and 80),
      seed_color    text not null default '#2a4fc7' check (seed_color ~ '^#[0-9a-f]{6}$'),
      updated_at    timestamptz not null default now()
    );

    -- Units form a tree. `path` is the chain of ids from the root, '/'-separated with a trailing '/', so
    -- "u is in the subtree of a" is `u.path like a.path || '%'` (index: text_pattern_ops).
    create table org_unit (
      id          uuid not null default gen_random_uuid() primary key,
      tenant_id   uuid not null references tenant on delete cascade,
      parent_id   uuid,
      name        text not null check (length(btrim(name)) between 1 and 80),
      path        text not null,
      created_at  timestamptz not null default now(),
      unique (tenant_id, id),
      foreign key (tenant_id, parent_id) references org_unit (tenant_id, id) on delete restrict
    );
    create unique index org_unit_one_root on org_unit (tenant_id) where parent_id is null;
    create unique index org_unit_sibling_name on org_unit (tenant_id, parent_id, lower(name));
    create index org_unit_path on org_unit (tenant_id, path text_pattern_ops);

    -- access ----------------------------------------------------------------------------------------
    create table role (
      id           uuid primary key default gen_random_uuid(),
      tenant_id    uuid references tenant on delete cascade,          -- null: built-in, shared by all tenants
      key          text not null check (key ~ '^[a-z][a-z0-9_]{1,39}$'),
      name         text not null check (length(btrim(name)) between 1 and 60),
      description  text not null default '',
      based_on     text,
      created_at   timestamptz not null default now()
    );
    create unique index role_builtin_key on role (key) where tenant_id is null;
    create unique index role_tenant_key on role (tenant_id, key) where tenant_id is not null;

    create table role_permission (
      role_id     uuid not null references role on delete cascade,
      tenant_id   uuid references tenant on delete cascade,
      permission  text not null,
      primary key (role_id, permission)
    );

    create table role_assignment (
      id           uuid primary key default gen_random_uuid(),
      tenant_id    uuid not null references tenant on delete cascade,
      user_id      uuid not null,
      role_id      uuid not null references role on delete restrict,
      org_unit_id  uuid not null,
      granted_by   uuid,
      created_at   timestamptz not null default now(),
      expires_at   timestamptz,
      unique (user_id, role_id, org_unit_id),
      foreign key (tenant_id, user_id) references app_user (tenant_id, id) on delete cascade,
      foreign key (tenant_id, org_unit_id) references org_unit (tenant_id, id) on delete restrict
    );
    create index role_assignment_user on role_assignment (tenant_id, user_id);

    -- A tenant may assign built-in roles or its own, never another tenant's.
    create function kairo_check_assignment_role() returns trigger language plpgsql as $$
    begin
      if not exists (select 1 from role r where r.id = new.role_id
                     and (r.tenant_id is null or r.tenant_id = new.tenant_id)) then
        raise exception 'role % does not belong to tenant %', new.role_id, new.tenant_id;
      end if;
      return new;
    end $$;
    create trigger role_assignment_role before insert or update on role_assignment
      for each row execute function kairo_check_assignment_role();

    -- audit: append-only (the app role gets no update or delete), hash-chained per tenant ---------------
    create table audit_entry (
      tenant_id     uuid not null references tenant on delete cascade,
      seq           bigint not null check (seq > 0),
      at            timestamptz not null default now(),
      actor_kind    text not null check (actor_kind in ('user', 'operator', 'system')),
      actor_id      uuid,
      acting_as_id  uuid,
      verb          text not null,
      object_type   text not null,
      object_id     text not null,
      payload       jsonb not null default '{}',
      prev_hash     text not null,
      hash          text not null,
      primary key (tenant_id, seq)
    );
    """)

    # Row-level security ------------------------------------------------------------------------------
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
    for table in SHARED_TABLES:
        op.execute(f"""
        alter table {table} enable row level security;
        alter table {table} force row level security;
        create policy tenant_rows on {table} to kairo_app
          using (tenant_id is null or tenant_id = (select kairo_current_tenant()))
          with check (tenant_id = (select kairo_current_tenant()));
        create policy tenant_isolation on {table} as restrictive to kairo_app
          using (tenant_id is null or tenant_id = (select kairo_current_tenant()))
          with check (tenant_id = (select kairo_current_tenant()));
        """)
    # The app sees and edits only its own tenant row; tenants are created by kairo_create_tenant().
    op.execute("""
    alter table tenant enable row level security;
    alter table tenant force row level security;
    create policy own_tenant on tenant for select to kairo_app using (id = (select kairo_current_tenant()));
    create policy own_tenant_update on tenant for update to kairo_app
      using (id = (select kairo_current_tenant())) with check (id = (select kairo_current_tenant()));
    """)

    # Cross-tenant entry points. They run as the owner (BYPASSRLS) and return only what sign-in needs.
    op.execute("""
    create function kairo_login_candidates(p_email text)
      returns table (tenant_id uuid, tenant_slug text, tenant_name text, user_id uuid, password_hash text)
      language sql stable security definer set search_path = public, pg_temp
      as $$
        select t.id, t.slug, coalesce(b.display_name, t.name), u.id, u.password_hash
          from app_user u join tenant t on t.id = u.tenant_id left join branding b on b.tenant_id = t.id
         where lower(u.email) = lower(p_email) and u.status = 'active' and t.status = 'active'
               and u.password_hash is not null
      $$;

    create function kairo_session_resolve(p_token_hash bytea)
      returns table (tenant_id uuid, user_id uuid, view_as_user_id uuid, created_at timestamptz,
                     last_used_at timestamptz, expires_at timestamptz)
      language sql stable security definer set search_path = public, pg_temp
      as $$
        select s.tenant_id, s.user_id, s.view_as_user_id, s.created_at, s.last_used_at, s.expires_at
          from user_session s
          join app_user u on u.id = s.user_id and u.status = 'active'
          join tenant t on t.id = s.tenant_id and t.status = 'active'
         where s.token_hash = p_token_hash
      $$;

    create function kairo_slug_available(p_slug text) returns boolean
      language sql stable security definer set search_path = public, pg_temp
      as $$ select not exists (select 1 from tenant where slug = lower(p_slug)) $$;

    create function kairo_create_tenant(p_slug text, p_name text, p_mode text) returns uuid
      language plpgsql volatile security definer set search_path = public, pg_temp
      as $$
      declare v_id uuid;
      begin
        insert into tenant (slug, name, mode) values (lower(p_slug), btrim(p_name), p_mode) returning id into v_id;
        insert into tenant_limits (tenant_id) values (v_id);
        return v_id;
      end $$;

    revoke all on function kairo_login_candidates(text), kairo_session_resolve(bytea),
                           kairo_slug_available(text), kairo_create_tenant(text, text, text) from public;
    grant execute on function kairo_login_candidates(text), kairo_session_resolve(bytea),
                              kairo_slug_available(text), kairo_create_tenant(text, text, text),
                              kairo_current_tenant() to kairo_app;

    grant usage on schema public to kairo_app;
    grant select, update on tenant to kairo_app;
    grant select on tenant_limits to kairo_app;
    grant select, insert, update, delete on app_user, user_session, branding, org_unit, role, role_permission,
                                             role_assignment to kairo_app;
    grant select, insert on audit_entry to kairo_app;
    """)

    for key, (name, description, permissions) in BUILTIN_ROLES.items():
        values = ", ".join(f"('{p}')" for p in permissions)
        op.execute(f"""
        with r as (insert into role (tenant_id, key, name, description)
                   values (null, '{key}', '{name}', '{description.replace("'", "''")}') returning id)
        insert into role_permission (role_id, tenant_id, permission)
        select r.id, null, p.permission from r, (values {values}) as p(permission);
        """)


def downgrade() -> None:
    op.execute("""
    drop table audit_entry, role_assignment, role_permission, role, org_unit, branding, user_session, app_user,
               tenant_limits, tenant cascade;
    drop function if exists kairo_login_candidates(text), kairo_session_resolve(bytea), kairo_slug_available(text),
                            kairo_create_tenant(text, text, text), kairo_check_assignment_role(), kairo_current_tenant();
    """)
