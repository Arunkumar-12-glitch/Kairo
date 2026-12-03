"""Data and analysis: metrics, the cause-and-effect map, readings, sandbox feeds, problems and the event outbox.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TENANT_TABLES = ["metric", "link", "link_side", "source", "reading", "feed", "injected_fault", "problem",
                 "problem_metric", "problem_event", "outbox", "analysis_queue"]


def upgrade() -> None:
    op.execute("""
    -- Each department may name a lead: problems whose cause lies there are routed to them.
    alter table org_unit add column lead_user_id uuid;
    alter table org_unit add foreign key (tenant_id, lead_user_id) references app_user (tenant_id, id)
      on delete set null (lead_user_id);

    create table metric (
      id                   uuid not null default gen_random_uuid() primary key,
      tenant_id            uuid not null references tenant on delete cascade,
      key                  text not null check (key ~ '^[a-z][a-z0-9_:]{0,62}$'),
      name                 text not null check (length(btrim(name)) between 1 and 80),
      description          text not null default '' check (length(description) <= 500),
      unit                 text not null default '' check (length(unit) <= 20),
      org_unit_id          uuid not null,
      kind                 text not null default 'source' check (kind in ('source', 'model')),
      direction            text not null default 'neutral' check (direction in ('up_good', 'down_good', 'neutral')),
      aggregation          text not null default 'sum' check (aggregation in ('sum', 'mean', 'last')),
      value_per_unit       double precision not null default 0 check (value_per_unit >= 0),
      granularity_seconds  int not null default 3600 check (granularity_seconds in (60, 300, 900, 3600, 86400)),
      min_delta_pct        double precision not null default 5 check (min_delta_pct >= 0),
      featured             boolean not null default false,
      created_at           timestamptz not null default now(),
      archived_at          timestamptz,
      unique (tenant_id, id),
      foreign key (tenant_id, org_unit_id) references org_unit (tenant_id, id) on delete restrict
    );
    create unique index metric_key on metric (tenant_id, key);

    create table link (
      id             uuid not null default gen_random_uuid() primary key,
      tenant_id      uuid not null references tenant on delete cascade,
      src_metric_id  uuid not null,
      dst_metric_id  uuid not null,
      lag_min        int not null default 0 check (lag_min >= 0),
      lag_max        int not null default 0 check (lag_max >= lag_min and lag_max <= 168),
      status         text not null check (status in ('proposed', 'approved', 'rejected')),
      provenance     text not null check (provenance in ('declared', 'data_suggested')),
      validation     text not null default 'unvalidated'
                       check (validation in ('supported', 'unsupported', 'untestable', 'unvalidated')),
      p_value        double precision,
      decided_by     uuid,
      created_by     uuid,
      created_at     timestamptz not null default now(),
      updated_at     timestamptz not null default now(),
      unique (tenant_id, id),
      unique (tenant_id, src_metric_id, dst_metric_id),
      check (src_metric_id <> dst_metric_id),
      foreign key (tenant_id, src_metric_id) references metric (tenant_id, id) on delete cascade,
      foreign key (tenant_id, dst_metric_id) references metric (tenant_id, id) on delete cascade
    );

    -- One row per department a link touches. Proposed links become approved when every side has confirmed.
    create table link_side (
      link_id       uuid not null,
      tenant_id     uuid not null references tenant on delete cascade,
      org_unit_id   uuid not null,
      confirmed_by  uuid,
      confirmed_at  timestamptz,
      primary key (link_id, org_unit_id),
      foreign key (tenant_id, link_id) references link (tenant_id, id) on delete cascade,
      foreign key (tenant_id, org_unit_id) references org_unit (tenant_id, id) on delete cascade
    );

    create table source (
      id            uuid not null default gen_random_uuid() primary key,
      tenant_id     uuid not null references tenant on delete cascade,
      kind          text not null check (kind in ('api', 'csv', 'simulator', 'model')),
      name          text not null check (length(btrim(name)) between 1 and 80),
      mode          text not null check (mode in ('live', 'sandbox')),
      created_at    timestamptz not null default now(),
      last_seen_at  timestamptz,
      unique (tenant_id, id)
    );

    create table reading (
      tenant_id  uuid not null references tenant on delete cascade,
      metric_id  uuid not null,
      ts         timestamptz not null,
      value      double precision not null,
      source_id  uuid,
      primary key (tenant_id, metric_id, ts),
      foreign key (tenant_id, metric_id) references metric (tenant_id, id) on delete cascade
    );

    -- A sandbox feed: a simulated clock that writes readings up to sim_now, never ahead (paper trading).
    create table feed (
      id            uuid not null default gen_random_uuid() primary key,
      tenant_id     uuid not null references tenant on delete cascade,
      source_id     uuid not null,
      scenario_key  text not null,
      seed          int not null,
      sim_start     timestamptz not null,
      sim_now       timestamptz not null,
      step_seconds  int not null,
      speed         double precision not null default 1 check (speed > 0 and speed <= 24),
      status        text not null default 'running' check (status in ('running', 'paused')),
      advanced_at   timestamptz not null default now(),
      unique (tenant_id),
      unique (tenant_id, id),
      foreign key (tenant_id, source_id) references source (tenant_id, id) on delete cascade
    );

    -- Ground truth: every fault started in a sandbox, so the product can show whether it found the cause.
    create table injected_fault (
      id          uuid not null default gen_random_uuid() primary key,
      tenant_id   uuid not null references tenant on delete cascade,
      feed_id     uuid not null,
      fault_key   text not null,
      metric_id   uuid not null,
      kind        text not null,
      params      jsonb not null default '{}',
      started_at  timestamptz not null,
      ended_at    timestamptz,
      created_by  uuid,
      unique (tenant_id, id),
      foreign key (tenant_id, feed_id) references feed (tenant_id, id) on delete cascade,
      foreign key (tenant_id, metric_id) references metric (tenant_id, id) on delete cascade
    );

    create table problem (
      id                   uuid not null default gen_random_uuid() primary key,
      tenant_id            uuid not null references tenant on delete cascade,
      number               int not null,
      status               text not null default 'open'
                             check (status in ('open', 'acknowledged', 'actioned', 'resolved')),
      granularity_seconds  int not null,
      opened_at            timestamptz not null,      -- data time (simulated in a sandbox)
      updated_at           timestamptz not null,
      last_change_at       timestamptz not null,
      explained_at         timestamptz,
      resolved_at          timestamptz,
      resolved_by          uuid,
      target_metric_id     uuid,
      root_metric_id       uuid,
      confidence           text check (confidence in ('High', 'Medium', 'Low')),
      explanation          jsonb,
      owner_org_unit_id    uuid,
      owner_user_id        uuid,
      due_at               timestamptz,
      escalation_level     int not null default 0,
      action               jsonb,
      cost                 double precision not null default 0,
      sandbox              boolean not null default false,
      created_at           timestamptz not null default now(),
      unique (tenant_id, id),
      unique (tenant_id, number)
    );
    create index problem_status on problem (tenant_id, status, opened_at desc);

    create table problem_metric (
      problem_id  uuid not null,
      tenant_id   uuid not null references tenant on delete cascade,
      metric_id   uuid not null,
      onset       timestamptz not null,
      start_at    timestamptz not null,
      end_at      timestamptz not null,
      peak_z      double precision not null,
      direction   int not null,
      delta_pct   double precision not null,
      delta_abs   double precision not null,
      ongoing     boolean not null,
      kind        text not null,
      primary key (problem_id, metric_id),
      foreign key (tenant_id, problem_id) references problem (tenant_id, id) on delete cascade,
      foreign key (tenant_id, metric_id) references metric (tenant_id, id) on delete cascade
    );

    create table problem_event (
      id          uuid not null default gen_random_uuid() primary key,
      tenant_id   uuid not null references tenant on delete cascade,
      problem_id  uuid not null,
      at          timestamptz not null default clock_timestamp(),
      data_at     timestamptz,
      actor_id    uuid,
      kind        text not null check (kind in ('opened', 'grew', 'explained', 'acknowledged', 'action_approved',
                                                'escalated', 'resolved', 'reopened', 'feedback')),
      payload     jsonb not null default '{}',
      foreign key (tenant_id, problem_id) references problem (tenant_id, id) on delete cascade
    );
    create index problem_event_problem on problem_event (tenant_id, problem_id, at);

    -- Events for live updates, written in the business transaction. Each api replica reads new rows through
    -- kairo_outbox_since and fans them out to that tenant's stream subscribers after a permission check.
    create table outbox (
      id          bigserial primary key,
      tenant_id   uuid not null references tenant on delete cascade,
      type        text not null,
      payload     jsonb not null default '{}',
      created_at  timestamptz not null default now()
    );
    create index outbox_created on outbox (created_at);

    -- Tenants with new readings waiting for analysis. The worker claims them.
    create table analysis_queue (
      tenant_id     uuid primary key references tenant on delete cascade,
      requested_at  timestamptz not null default now()
    );

    -- Liveness of the worker leader, for /health/ready. Holds no tenant data.
    create table worker_heartbeat (
      id         int primary key check (id = 1),
      beat_at    timestamptz not null,
      pid        int not null,
      last_error text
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
    -- Worker entry points: which tenants have work. They return ids only, never tenant data.
    create function kairo_worker_feeds() returns table (tenant_id uuid)
      language sql stable security definer set search_path = public, pg_temp
      as $$ select f.tenant_id from feed f join tenant t on t.id = f.tenant_id
             where f.status = 'running' and t.status = 'active' $$;

    create function kairo_worker_claim_analysis(p_limit int) returns table (tenant_id uuid)
      language sql volatile security definer set search_path = public, pg_temp
      as $$ delete from analysis_queue q where q.tenant_id in (
               select a.tenant_id from analysis_queue a join tenant t on t.id = a.tenant_id
                where t.status = 'active' order by a.requested_at limit p_limit for update skip locked)
             returning q.tenant_id $$;

    create function kairo_worker_open_problem_tenants() returns table (tenant_id uuid)
      language sql stable security definer set search_path = public, pg_temp
      as $$ select distinct p.tenant_id from problem p join tenant t on t.id = p.tenant_id
             where p.status = 'open' and p.due_at is not null and t.status = 'active' $$;

    create function kairo_outbox_since(p_after bigint, p_limit int)
      returns table (id bigint, tenant_id uuid, type text, payload jsonb)
      language sql stable security definer set search_path = public, pg_temp
      as $$ select o.id, o.tenant_id, o.type, o.payload from outbox o where o.id > p_after
             order by o.id limit p_limit $$;

    create function kairo_outbox_last() returns bigint
      language sql stable security definer set search_path = public, pg_temp
      as $$ select coalesce(max(id), 0) from outbox $$;

    create function kairo_outbox_prune(p_keep interval) returns int
      language sql volatile security definer set search_path = public, pg_temp
      as $$ with d as (delete from outbox where created_at < now() - p_keep returning 1) select count(*)::int from d $$;

    revoke all on function kairo_worker_feeds(), kairo_worker_claim_analysis(int),
                           kairo_worker_open_problem_tenants(), kairo_outbox_since(bigint, int), kairo_outbox_last(),
                           kairo_outbox_prune(interval) from public;
    grant execute on function kairo_worker_feeds(), kairo_worker_claim_analysis(int),
                              kairo_worker_open_problem_tenants(), kairo_outbox_since(bigint, int),
                              kairo_outbox_last(), kairo_outbox_prune(interval) to kairo_app;

    grant select, insert, update, delete on metric, link, link_side, source, reading, feed, injected_fault, problem,
                                             problem_metric, problem_event, analysis_queue to kairo_app;
    grant select, insert on outbox to kairo_app;
    grant usage on sequence outbox_id_seq to kairo_app;
    grant select, insert, update on worker_heartbeat to kairo_app;
    """)


def downgrade() -> None:
    op.execute("""
    drop function if exists kairo_worker_feeds(), kairo_worker_claim_analysis(int),
                            kairo_worker_open_problem_tenants(), kairo_outbox_since(bigint, int), kairo_outbox_last(),
                            kairo_outbox_prune(interval);
    drop table worker_heartbeat, analysis_queue, outbox, problem_event, problem_metric, problem, injected_fault, feed,
               reading, source, link_side, link, metric cascade;
    alter table org_unit drop column lead_user_id;
    """)
