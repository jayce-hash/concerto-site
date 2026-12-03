-- Concerto, Reprise and Medley: purchase and account protection. Staged Dec 3 2026.
--
-- BOTH PARTS WERE RUN in the Supabase SQL Editor on Dec 3 2026 (PART 2 first, then PART 1), and
-- checked afterwards: the rule blocks a phone's change, 2 members unchanged, 8 columns on show_passes.
-- Kept here as the record of what was run. Safe to run again; every statement is repeatable.
-- It adds three columns, one index and two triggers. It deletes nothing, rewrites no
-- existing row, and revokes no pass or membership.
--
-- Checked on Dec 2 2026 (read-only) before this was written:
--   * profiles: a signed-in person may update their own row, and has UPDATE on is_premium,
--     premium_tier and premium_expires_at. PART 2 closes that.
--   * 2 members, both set by hand on purpose; 39 non-members. PART 2 changes none of them.
--   * show_passes is empty, so the one-pass-per-purchase index in PART 1 cannot conflict.

-- ---------------------------------------------------------------------------------------
-- PART 1. Each pass knows its show, and the server is the record of who holds one.
-- Until this runs, the passes function answers "not ready" and the apps behave as before.
-- ---------------------------------------------------------------------------------------
alter table public.show_passes add column if not exists event_id text;
alter table public.show_passes add column if not exists product_id text;
alter table public.show_passes add column if not exists refunded_at timestamptz;

-- One purchase, one pass.
create unique index if not exists show_passes_one_per_purchase
  on public.show_passes (transaction_id) where transaction_id is not null;
-- One pass per show per person.
create unique index if not exists show_passes_one_per_show
  on public.show_passes (user_id, event_id) where event_id is not null;

-- The table stays closed to phones and browsers (row level security on, no policies), as it
-- was. The apps ask the passes function, which answers only for the signed-in person.

-- ---------------------------------------------------------------------------------------
-- PART 2. Membership is set by the server only.
-- The apps and the site read is_premium; only the RevenueCat and Stripe webhooks (service
-- role) set it. This makes the database say so. A change to these three columns from a phone
-- or a browser is ignored; every other column on the row saves as before. Existing members
-- keep exactly what they have, and the SQL Editor can still set a member by hand.
-- ---------------------------------------------------------------------------------------
create or replace function public.keep_membership_server_set() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if coalesce(auth.role(), '') in ('authenticated', 'anon') then
    if tg_op = 'UPDATE' then
      new.is_premium := old.is_premium;
      new.premium_tier := old.premium_tier;
      new.premium_expires_at := old.premium_expires_at;
    else
      new.is_premium := false;
      new.premium_tier := null;
      new.premium_expires_at := null;
    end if;
  end if;
  return new;
end $$;

drop trigger if exists keep_membership_server_set_update on public.profiles;
create trigger keep_membership_server_set_update before update on public.profiles
  for each row execute function public.keep_membership_server_set();
drop trigger if exists keep_membership_server_set_insert on public.profiles;
create trigger keep_membership_server_set_insert before insert on public.profiles
  for each row execute function public.keep_membership_server_set();

-- To undo PART 2 at any time:
-- drop trigger if exists keep_membership_server_set_update on public.profiles;
-- drop trigger if exists keep_membership_server_set_insert on public.profiles;
