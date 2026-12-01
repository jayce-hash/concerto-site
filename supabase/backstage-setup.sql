-- Concerto Backstage: run once in the Supabase SQL editor.
-- Two tables. Both are locked: row level security is on and there are no policies, so the
-- only thing that can read or write them is the Backstage function on Netlify.

create table if not exists public.backstage_admins (
  email text primary key,
  name text,
  added_at timestamptz not null default now()
);

create table if not exists public.backstage_changes (
  id uuid primary key default gen_random_uuid(),
  kind text not null check (kind in ('venue', 'tour', 'setlist')),
  slug text not null,
  action text not null default 'upsert' check (action in ('upsert', 'remove')),
  data jsonb not null default '{}'::jsonb,
  note text,
  source_url text,
  status text not null default 'pending' check (status in ('pending', 'publishing', 'published', 'failed', 'held')),
  error text,
  created_by text not null,
  created_at timestamptz not null default now(),
  published_at timestamptz,
  commit_sha text
);
create index if not exists backstage_changes_status on public.backstage_changes (status, created_at);

alter table public.backstage_admins enable row level security;
alter table public.backstage_changes enable row level security;

-- Who can sign in to Backstage. Replace the address below with the email you sign in to
-- Concerto with, keep the quotes, then run this file.
insert into public.backstage_admins (email, name)
values (lower('PUT-YOUR-SIGN-IN-EMAIL-HERE'), 'Jayce')
on conflict (email) do nothing;
