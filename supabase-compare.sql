-- IAL Paper Tracker: "how you compare"
-- Paste this whole file into Supabase > SQL Editor > New query, then press Run. Safe to run more than once.
--
-- Lets a signed-in student ask one question about one paper: how many OTHER students have logged it,
-- and how many of them scored lower than a given mark. It uses each student's best mark on that paper.
-- It never returns names, emails, ids or individual marks, and it returns nothing at all unless
-- at least 10 other students have logged the paper.

create or replace function public.paper_compare(p_unit text, p_series text, p_variant text, p_raw numeric)
returns table (n integer, below integer)
language sql stable security definer set search_path = '' as $$
  select count(*)::integer, (count(*) filter (where b.best < p_raw))::integer
  from (
    select a.user_id, max((a.body->>'raw')::numeric) as best
    from public.attempts a
    where auth.uid() is not null
      and a.user_id <> auth.uid()
      and a.body->>'unit' = p_unit
      and a.body->>'series' = p_series
      and p_series <> 'custom'
      and coalesce(a.body->>'variant', '') = coalesce(p_variant, '')
      and jsonb_typeof(a.body->'raw') = 'number'
    group by a.user_id
  ) b
  having count(*) >= 10;
$$;

revoke execute on function public.paper_compare(text, text, text, numeric) from public, anon;
grant execute on function public.paper_compare(text, text, text, numeric) to authenticated;
