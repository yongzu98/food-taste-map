-- 음식 취향 지도 · Supabase 테이블 설계 (MVP)
-- 사용법: Supabase 대시보드 → SQL Editor → New query → 이 파일 내용을 통째로 붙여넣고 Run
-- 로그인 화면 없이 '익명 계정'으로 쓰기 때문에, Authentication 설정에서 Anonymous sign-ins 를 켜야 합니다.

-- 1) 사용자 프로필: 닉네임과 공개 여부
create table if not exists public.profiles (
  id         uuid primary key references auth.users(id) on delete cascade,
  nick       text not null default '익명' check (char_length(nick) between 1 and 16),
  is_public  boolean not null default true,         -- false면 다른 사람 매칭·추천에 쓰이지 않음
  updated_at timestamptz not null default now()
);

-- 2) 맛집 기록: 사용자가 직접 입력·확인한 정보만 저장 (카카오 검색 결과 원본은 저장하지 않음)
create table if not exists public.places (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null default auth.uid() references auth.users(id) on delete cascade,
  name       text not null check (char_length(name) between 1 and 40),
  lat        double precision not null check (lat between 33 and 39),
  lng        double precision not null check (lng between 124 and 132),
  region     text not null default '' check (char_length(region) <= 20),
  cat        text not null default '기타',
  menu       text not null default '' check (char_length(menu) <= 40),
  memo       text not null default '' check (char_length(memo) <= 140),
  rating     smallint not null check (rating between 1 and 5),
  zone       text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists places_user_idx on public.places(user_id);
create index if not exists places_geo_idx  on public.places(lat, lng);

-- 3) 권한(RLS): 내 기록은 나만 쓰고 고칠 수 있고, 공개한 사람의 기록은 누구나 읽을 수 있음
alter table public.profiles enable row level security;
alter table public.places   enable row level security;

drop policy if exists "profiles read"   on public.profiles;
drop policy if exists "profiles insert" on public.profiles;
drop policy if exists "profiles update" on public.profiles;
create policy "profiles read"   on public.profiles for select using (is_public or id = auth.uid());
create policy "profiles insert" on public.profiles for insert with check (id = auth.uid());
create policy "profiles update" on public.profiles for update using (id = auth.uid()) with check (id = auth.uid());

drop policy if exists "places read"   on public.places;
drop policy if exists "places insert" on public.places;
drop policy if exists "places update" on public.places;
drop policy if exists "places delete" on public.places;
create policy "places read" on public.places for select using (
  user_id = auth.uid()
  or exists (select 1 from public.profiles pr where pr.id = places.user_id and pr.is_public)
);
create policy "places insert" on public.places for insert with check (user_id = auth.uid());
create policy "places update" on public.places for update using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "places delete" on public.places for delete using (user_id = auth.uid());

-- 3-1) Data API 접근 권한 (프로젝트 생성 때 'Grant API access to new tables automatically'를 꺼도 동작하도록)
--      익명 계정도 로그인 상태로 취급되어 authenticated 역할을 씀. 실제로 무엇을 읽고 쓸 수 있는지는 위 RLS 규칙이 결정
grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on public.profiles, public.places to authenticated;

-- 4) 수정 시각 자동 갱신
create or replace function public.touch_updated_at() returns trigger language plpgsql as $$
begin new.updated_at = now(); return new; end $$;
drop trigger if exists places_touch on public.places;
create trigger places_touch before update on public.places for each row execute function public.touch_updated_at();
drop trigger if exists profiles_touch on public.profiles;
create trigger profiles_touch before update on public.profiles for each row execute function public.touch_updated_at();
