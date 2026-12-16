-- Esquema propuesto para guardar los resultados del motor (fase 2).
-- No aplicado todavía: revisar antes de crear en un proyecto de Supabase.

create table clientes (
  id uuid primary key default gen_random_uuid(),
  nombre text not null,
  nit text,
  software text,
  municipio_ica text,
  config jsonb not null,          -- contenido de config/cliente_*.json
  creado timestamptz default now()
);

create table periodos (
  id uuid primary key default gen_random_uuid(),
  cliente_id uuid references clientes(id) on delete cascade,
  periodo text not null,          -- AAAA-MM
  estado text default 'borrador', -- borrador | revisado | presentado
  total_350 numeric,
  total_reteica numeric,
  ejecutado timestamptz default now(),
  unique (cliente_id, periodo)
);

create table hallazgos (
  id bigint generated always as identity primary key,
  periodo_id uuid references periodos(id) on delete cascade,
  comprobante text, tercero text, persona text, impuesto text, concepto text, cuenta text,
  tarifa numeric, base numeric, contabilizada numeric, esperada numeric,
  estado text check (estado in ('OK','DIFERENCIA','OMISION','REVISAR')),
  observacion text, norma text,
  resuelto boolean default false, nota_contador text
);

create table casillas_350 (
  periodo_id uuid references periodos(id) on delete cascade,
  casilla int, valor numeric,
  primary key (periodo_id, casilla)
);

alter table clientes enable row level security;
alter table periodos enable row level security;
alter table hallazgos enable row level security;
alter table casillas_350 enable row level security;
