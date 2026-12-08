-- 복구 링크 (다른 기기 연결) · Supabase SQL Editor에서 한 번 실행
-- 기기마다 익명 계정이 따로 생기므로, 복구 코드로 '지도 주인' 계정에 연결해 같은 지도를 쓰게 한다.
create table if not exists public.device_links (
  user_id uuid primary key references auth.users(id) on delete cascade,
  owner   uuid not null references auth.users(id) on delete cascade,
  linked_at timestamptz not null default now()
);
create table if not exists public.recovery_codes (
  owner uuid primary key references auth.users(id) on delete cascade,
  code_hash text not null unique,      -- 코드 원문은 저장하지 않고 sha256 해시만
  created_at timestamptz not null default now()
);
alter table public.device_links enable row level security;
alter table public.recovery_codes enable row level security;
revoke all on public.device_links, public.recovery_codes from anon, authenticated;

create or replace function public.my_owner() returns uuid
language sql stable security definer set search_path = '' as $$
  select coalesce((select owner from public.device_links where user_id = auth.uid()), auth.uid());
$$;

create or replace function public.create_recovery_code() returns text
language plpgsql security definer set search_path = '' as $$
declare o uuid := public.my_owner(); c text;
begin
  if o is null then raise exception 'not signed in'; end if;
  c := encode(extensions.gen_random_bytes(12), 'hex');
  insert into public.recovery_codes(owner, code_hash) values (o, encode(extensions.digest(c, 'sha256'), 'hex'))
  on conflict (owner) do update set code_hash = excluded.code_hash, created_at = now();
  return c;
end $$;

create or replace function public.redeem_recovery_code(code text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare me uuid := auth.uid(); o uuid;
begin
  if me is null then raise exception 'not signed in'; end if;
  select owner into o from public.recovery_codes where code_hash = encode(extensions.digest(lower(trim(code)), 'sha256'), 'hex');
  if o is null then raise exception 'invalid code'; end if;
  if o = me or o = public.my_owner() then return o; end if;
  update public.places set user_id = o where user_id = me;
  update public.device_links set owner = o where owner = me;
  delete from public.profiles where id = me;
  insert into public.device_links(user_id, owner) values (me, o)
  on conflict (user_id) do update set owner = excluded.owner, linked_at = now();
  return o;
end $$;

revoke execute on function public.my_owner(), public.create_recovery_code(), public.redeem_recovery_code(text) from public, anon;
grant execute on function public.my_owner(), public.create_recovery_code(), public.redeem_recovery_code(text) to authenticated;

alter table public.places alter column user_id set default public.my_owner();
drop policy if exists "places read" on public.places;
drop policy if exists "places insert" on public.places;
drop policy if exists "places update" on public.places;
drop policy if exists "places delete" on public.places;
create policy "places read" on public.places for select using (
  user_id = (select public.my_owner())
  or exists (select 1 from public.profiles pr where pr.id = places.user_id and pr.is_public));
create policy "places insert" on public.places for insert with check (user_id = (select public.my_owner()));
create policy "places update" on public.places for update using (user_id = (select public.my_owner())) with check (user_id = (select public.my_owner()));
create policy "places delete" on public.places for delete using (user_id = (select public.my_owner()));
drop policy if exists "profiles read" on public.profiles;
drop policy if exists "profiles insert" on public.profiles;
drop policy if exists "profiles update" on public.profiles;
create policy "profiles read" on public.profiles for select using (is_public or id = (select public.my_owner()));
create policy "profiles insert" on public.profiles for insert with check (id = (select public.my_owner()));
create policy "profiles update" on public.profiles for update using (id = (select public.my_owner())) with check (id = (select public.my_owner()));
