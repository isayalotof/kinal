-- Create database
CREATE DATABASE IF NOT EXISTS surveillance;

-- Use database
USE surveillance;

-- Create cameras table
CREATE TABLE IF NOT EXISTS cameras (
    id UInt32,
    identifier String,
    purpose String,
    url String,
    install_date DateTime,
    is_active UInt8,
    created_at DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY id;

-- Create camera_events table with partitioning by date
CREATE TABLE IF NOT EXISTS camera_events (
    event_id UUID DEFAULT generateUUIDv4(),
    date_time DateTime,
    type_log String,
    ip_cam String,
    zone Nullable(String),
    in_count Nullable(UInt32),
    out_count Nullable(UInt32),
    direction Nullable(String),
    type_object Array(String),
    from_zone Nullable(UInt32),
    to_zone Nullable(UInt32),
    objects String,  -- JSON string for flexible object storage
    processed_at DateTime DEFAULT now(),

    INDEX idx_datetime date_time TYPE minmax GRANULARITY 1,
    INDEX idx_type type_log TYPE set(0) GRANULARITY 1,
    INDEX idx_ip ip_cam TYPE bloom_filter GRANULARITY 1
) ENGINE = MergeTree()
PARTITION BY toYYYYMM(date_time)
ORDER BY (date_time, ip_cam, type_log)
TTL date_time + INTERVAL 90 DAY;  -- Auto-cleanup after 90 days

-- Create materialized view for hourly aggregations
CREATE MATERIALIZED VIEW IF NOT EXISTS camera_events_hourly
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(hour)
ORDER BY (hour, ip_cam, type_log)
AS SELECT
    toStartOfHour(date_time) as hour,
    ip_cam,
    type_log,
    count() as event_count,
    sum(in_count) as total_in,
    sum(out_count) as total_out
FROM camera_events
GROUP BY hour, ip_cam, type_log;

-- Create materialized view for daily aggregations
CREATE MATERIALIZED VIEW IF NOT EXISTS camera_events_daily
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(day)
ORDER BY (day, ip_cam, type_log)
AS SELECT
    toDate(date_time) as day,
    ip_cam,
    type_log,
    count() as event_count,
    sum(in_count) as total_in,
    sum(out_count) as total_out
FROM camera_events
GROUP BY day, ip_cam, type_log;
