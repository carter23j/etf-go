-- Market snapshots: observation date is not a trading date.
create table if not exists public.market_snapshots (
 kind text not null check (kind in ('stock','etf')),
 market text not null,
 code text not null,
 observed_on date not null,
 name text,
 price numeric check (price >= 0),
 market_cap numeric check (market_cap >= 0),
 payload jsonb not null,
 primary key (kind,market,code,observed_on)
);
create index if not exists market_snapshots_lookup on public.market_snapshots(code,observed_on desc);
alter table public.market_snapshots enable row level security;
revoke all on public.market_snapshots from anon, authenticated;
