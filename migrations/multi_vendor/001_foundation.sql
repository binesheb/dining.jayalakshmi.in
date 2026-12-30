-- DIN-VND-002: standalone additive migration; not wired to startup.
BEGIN;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE SCHEMA IF NOT EXISTS dining_vendor;
CREATE TABLE IF NOT EXISTS dining_vendor.organizations (
 id uuid PRIMARY KEY, external_srm_id text UNIQUE, display_name text NOT NULL CHECK(length(trim(display_name))>0), enabled boolean NOT NULL DEFAULT true, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS dining_vendor.memberships (
 id uuid PRIMARY KEY, vendor_id uuid NOT NULL REFERENCES dining_vendor.organizations(id), identity_subject text NOT NULL CHECK(length(trim(identity_subject))>0), role text NOT NULL CHECK(role IN ('vendor_manager','menu_editor','requirements_viewer')), enabled boolean NOT NULL DEFAULT true, UNIQUE(vendor_id,identity_subject)
);
CREATE TABLE IF NOT EXISTS dining_vendor.contracts (
 id uuid PRIMARY KEY, vendor_id uuid NOT NULL REFERENCES dining_vendor.organizations(id), reference text NOT NULL, validity daterange NOT NULL CHECK(NOT isempty(validity) AND NOT lower_inf(validity)), state text NOT NULL CHECK(state IN ('draft','active','closed')), revision integer NOT NULL DEFAULT 1 CHECK(revision>0), UNIQUE(id,vendor_id,validity), UNIQUE(vendor_id,reference,revision)
);
CREATE TABLE IF NOT EXISTS dining_vendor.assignments (
 id uuid PRIMARY KEY, contract_id uuid NOT NULL, vendor_id uuid NOT NULL, contract_validity daterange NOT NULL, showroom_code text NOT NULL REFERENCES public.dining_showrooms(code), meal text NOT NULL CHECK(meal IN ('breakfast','lunch','evening_snacks','dinner')), validity daterange NOT NULL CHECK(NOT isempty(validity) AND NOT lower_inf(validity)), state text NOT NULL CHECK(state IN ('draft','active','closed')),
 FOREIGN KEY(contract_id,vendor_id,contract_validity) REFERENCES dining_vendor.contracts(id,vendor_id,validity),
 CHECK(validity <@ contract_validity),
 UNIQUE(id,vendor_id,showroom_code,meal,validity),
 EXCLUDE USING gist(showroom_code WITH =,meal WITH =,validity WITH &&) WHERE(state='active')
);
CREATE TABLE IF NOT EXISTS dining_vendor.menus (
 id uuid PRIMARY KEY, assignment_id uuid NOT NULL, vendor_id uuid NOT NULL, showroom_code text NOT NULL, meal text NOT NULL, assignment_validity daterange NOT NULL, service_date date NOT NULL, revision integer NOT NULL CHECK(revision>0), status text NOT NULL CHECK(status IN ('draft','published','superseded')), items jsonb NOT NULL CHECK(jsonb_typeof(items)='array' AND jsonb_array_length(items)<=30), created_by text NOT NULL, published_by text, created_at timestamptz NOT NULL DEFAULT now(), published_at timestamptz,
 FOREIGN KEY(assignment_id,vendor_id,showroom_code,meal,assignment_validity) REFERENCES dining_vendor.assignments(id,vendor_id,showroom_code,meal,validity),
 CHECK(service_date <@ assignment_validity), CHECK(status='draft' OR (published_by IS NOT NULL AND published_at IS NOT NULL)), UNIQUE(showroom_code,service_date,meal,revision)
);
CREATE UNIQUE INDEX IF NOT EXISTS one_published_menu ON dining_vendor.menus(showroom_code,service_date,meal) WHERE status='published';
CREATE TABLE IF NOT EXISTS dining_vendor.menu_audit (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, menu_id uuid NOT NULL REFERENCES dining_vendor.menus(id), actor_subject text NOT NULL, action text NOT NULL, request_id uuid NOT NULL, occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS dining_vendor.legacy_archive (
 service_date date PRIMARY KEY, original_row jsonb NOT NULL, source_hash text NOT NULL CHECK(source_hash ~ '^[0-9a-f]{64}$'), archived_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS dining_vendor.migration_ledger (
 service_date date NOT NULL REFERENCES dining_vendor.legacy_archive(service_date), showroom_code text NOT NULL REFERENCES public.dining_showrooms(code), meal text NOT NULL CHECK(meal IN ('breakfast','lunch','evening_snacks','dinner')), approved_by text NOT NULL, menu_id uuid UNIQUE REFERENCES dining_vendor.menus(id), PRIMARY KEY(service_date,showroom_code,meal)
);
COMMIT;
