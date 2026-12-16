-- Permitnear schema, version 1.
-- Geography columns use WGS 84 (EPSG:4326); distances are in meters.

CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE counties (
    fips        char(5) PRIMARY KEY,
    state       char(2) NOT NULL,
    name        text NOT NULL,              -- "Calcasieu Parish"
    short_name  text NOT NULL,              -- "Calcasieu"
    centroid    geography(Point, 4326) NOT NULL
);
CREATE INDEX counties_state_name_idx ON counties (state, lower(short_name));

CREATE TABLE facilities (
    id                  bigserial PRIMARY KEY,
    state               char(2) NOT NULL,
    facility_key        text NOT NULL,      -- agency facility id, or normalized name
    name                text NOT NULL,
    address             text,
    city                text,
    county              text,
    county_fips         char(5) REFERENCES counties (fips),
    zip_code            text,
    location            geography(Point, 4326),
    location_precision  text NOT NULL DEFAULT 'none'
        CHECK (location_precision IN ('exact', 'address', 'county', 'none')),
    location_source     text,               -- agency | census | frs | nominatim | county | manual
    location_note       text,               -- e.g. legal land description
    frs_registry_id     text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (state, facility_key)
);
CREATE INDEX facilities_location_gix ON facilities USING gist (location);

CREATE TABLE notices (
    id                        bigserial PRIMARY KEY,
    slug                      text NOT NULL UNIQUE,
    source                    text NOT NULL,
    source_id                 text NOT NULL,
    state                     char(2) NOT NULL,
    agency                    text NOT NULL,
    facility_id               bigint NOT NULL REFERENCES facilities (id),
    facility_name             text NOT NULL,
    title                     text NOT NULL,
    permit_number             text,
    permit_kind               text NOT NULL,
    action                    text NOT NULL,
    stage                     text NOT NULL CHECK (stage IN ('draft', 'proposed', 'hearing', 'final')),
    description               text,
    pollutants                jsonb NOT NULL DEFAULT '[]',
    documents                 jsonb NOT NULL DEFAULT '[]',
    published_on              date,
    comment_start             date,
    comment_deadline          date,
    hearing_on                date,
    hearing_details           text,
    issued_on                 date,
    comment_url               text,
    comment_email             text,
    comment_address           text,
    contact_name              text,
    contact_phone             text,
    contact_email             text,
    files_location            text,
    ej_community              boolean,
    source_url                text NOT NULL,
    decision                  text CHECK (decision IN ('issued', 'denied', 'withdrawn')),
    decision_url              text,
    response_to_comments_url  text,
    plain                     jsonb NOT NULL,      -- {"en": {...}, "es": {...}}
    raw                       jsonb NOT NULL,      -- what the scraper saw, for debugging
    content_hash              text NOT NULL,
    first_seen_at             timestamptz NOT NULL DEFAULT now(),
    last_seen_at              timestamptz NOT NULL DEFAULT now(),
    updated_at                timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, source_id)
);
CREATE INDEX notices_deadline_idx ON notices (comment_deadline);
CREATE INDEX notices_state_idx ON notices (state, comment_deadline DESC);
CREATE INDEX notices_permit_idx ON notices (state, permit_number);

-- Timeline shown on each notice page: published, hearing set, deadline moved, final decision.
CREATE TABLE notice_events (
    id           bigserial PRIMARY KEY,
    notice_id    bigint NOT NULL REFERENCES notices (id) ON DELETE CASCADE,
    kind         text NOT NULL
        CHECK (kind IN ('published', 'hearing', 'deadline_changed', 'final', 'removed')),
    happened_on  date,
    detail       text,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX notice_events_notice_idx ON notice_events (notice_id, created_at);

-- Schools and other places where sensitive people spend their days.
CREATE TABLE sites (
    id         bigserial PRIMARY KEY,
    kind       text NOT NULL CHECK (kind IN ('school', 'childcare', 'hospital', 'other')),
    name       text NOT NULL,
    address    text,
    city       text,
    state      char(2),
    source     text NOT NULL,
    source_id  text NOT NULL,
    location   geography(Point, 4326) NOT NULL,
    UNIQUE (source, source_id)
);
CREATE INDEX sites_location_gix ON sites USING gist (location);

-- Census block-group centers of population, to estimate who lives nearby.
CREATE TABLE population_points (
    geoid       text PRIMARY KEY,
    population  integer NOT NULL,
    location    geography(Point, 4326) NOT NULL
);
CREATE INDEX population_points_location_gix ON population_points USING gist (location);

CREATE TABLE subscribers (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    channel             text NOT NULL CHECK (channel IN ('email', 'sms')),
    address             text NOT NULL,      -- lower-case email or E.164 phone number
    locale              text NOT NULL DEFAULT 'en' CHECK (locale IN ('en', 'es')),
    token               text NOT NULL UNIQUE,   -- secret used in manage and unsubscribe links
    confirm_code_hash   text,               -- SMS: sha256 of the 6-digit code
    confirm_attempts    integer NOT NULL DEFAULT 0,
    confirm_expires_at  timestamptz,
    confirmed_at        timestamptz,
    unsubscribed_at     timestamptz,
    created_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (channel, address)
);

CREATE TABLE watch_areas (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    subscriber_id  uuid NOT NULL REFERENCES subscribers (id) ON DELETE CASCADE,
    label          text,
    kind           text NOT NULL CHECK (kind IN ('radius', 'polygon')),
    center         geography(Point, 4326),
    radius_m       integer CHECK (radius_m BETWEEN 100 AND 50000),
    area           geography(Polygon, 4326) NOT NULL,
    county_fips    char(5)[] NOT NULL DEFAULT '{}',
    -- An area only triggers alerts once the subscriber confirms it from their own
    -- inbox or phone, so nobody can add areas to someone else's alerts.
    confirmed_at   timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX watch_areas_area_gix ON watch_areas USING gist (area);
CREATE INDEX watch_areas_subscriber_idx ON watch_areas (subscriber_id);
CREATE INDEX watch_areas_counties_idx ON watch_areas USING gin (county_fips);

-- One row per (subscriber, notice, kind): makes every alert idempotent.
CREATE TABLE alerts (
    id             bigserial PRIMARY KEY,
    subscriber_id  uuid NOT NULL REFERENCES subscribers (id) ON DELETE CASCADE,
    notice_id      bigint NOT NULL REFERENCES notices (id) ON DELETE CASCADE,
    kind           text NOT NULL CHECK (kind IN ('new', 'hearing', 'reminder', 'decision')),
    distance_m     integer,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (subscriber_id, notice_id, kind)
);

-- Messages waiting to be sent. The site and the pipeline write here; the worker sends.
CREATE TABLE outbox (
    id          bigserial PRIMARY KEY,
    channel     text NOT NULL CHECK (channel IN ('email', 'sms')),
    recipient   text NOT NULL,
    subject     text,
    body_text   text NOT NULL,
    body_html   text,
    headers     jsonb NOT NULL DEFAULT '{}',
    status      text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'failed')),
    attempts    integer NOT NULL DEFAULT 0,
    last_error  text,
    send_after  timestamptz NOT NULL DEFAULT now(),
    created_at  timestamptz NOT NULL DEFAULT now(),
    sent_at     timestamptz
);
CREATE INDEX outbox_pending_idx ON outbox (send_after) WHERE status = 'pending';

CREATE FUNCTION outbox_notify() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    PERFORM pg_notify('outbox', NEW.id::text);
    RETURN NEW;
END;
$$;
CREATE TRIGGER outbox_notify AFTER INSERT ON outbox FOR EACH ROW EXECUTE FUNCTION outbox_notify();

CREATE TABLE scraper_runs (
    id           bigserial PRIMARY KEY,
    source       text NOT NULL,
    started_at   timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz,
    ok           boolean,
    notices      integer,
    new_notices  integer,
    error        text
);
CREATE INDEX scraper_runs_source_idx ON scraper_runs (source, started_at DESC);

CREATE TABLE geocode_cache (
    provider    text NOT NULL,
    query       text NOT NULL,
    result      jsonb,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (provider, query)
);

-- Simple fixed-window counters used by the website to slow down abuse.
CREATE TABLE rate_limits (
    key           text NOT NULL,
    window_start  timestamptz NOT NULL,
    hits          integer NOT NULL DEFAULT 0,
    PRIMARY KEY (key, window_start)
);
