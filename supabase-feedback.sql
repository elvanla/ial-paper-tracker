-- Feedback form (account menu and footer link on the site).
-- Run this once in Supabase: SQL Editor > New query > paste > Run.
-- Until it is run, the form offers "Email it instead" and nothing is stored.
-- To read feedback: Supabase > Table Editor > feedback.

create table if not exists public.feedback (
  id         bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  user_id    uuid references auth.users(id) on delete set null,
  page       text check (char_length(page) <= 40),
  message    text not null check (char_length(message) between 1 and 2000)
);

alter table public.feedback enable row level security;

-- Visitors and signed-in users can add a row. Nobody can read, change or delete rows through the site:
-- there is no select, update or delete policy, so only the project owner sees them in the dashboard.
drop policy if exists "send feedback" on public.feedback;
create policy "send feedback" on public.feedback for insert to anon, authenticated
  with check (user_id is null or user_id = (select auth.uid()));

revoke all on public.feedback from anon, authenticated;
grant insert on public.feedback to anon, authenticated;
