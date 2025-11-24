# System Architecture

## Overview

The Surveillance Event System is built on an event-driven architecture using message queues for asynchronous processing. This design enables high throughput, low latency, and horizontal scalability.

## Architecture Diagram

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           Camera Infrastructure                           │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐       │
│  │Camera 1 │  │Camera 2 │  │Camera 3 │  │Camera N │  │ Sensors │       │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘       │
└───────┼────────────┼────────────┼────────────┼────────────┼──────────────┘
        │            │            │            │            │
        └────────────┴────────────┴────────────┴────────────┘
                                  │
                                  ▼
        ┌─────────────────────────────────────────────────┐
        │              API Gateway / Load Balancer         │
        └──────────────────────┬──────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                           Application Layer                               │
│                                                                           │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                        FastAPI Application                        │   │
│  │                                                                   │   │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐                 │   │
│  │  │  Events    │  │   Health   │  │  Cameras   │                 │   │
│  │  │    API     │  │   Checks   │  │    API     │                 │   │
│  │  └─────┬──────┘  └────────────┘  └────────────┘                 │   │
│  │        │                                                          │   │
│  │        │  ┌──────────────────────────────────────┐               │   │
│  │        └─▶│      Event Service                   │               │   │
│  │           │  - Validation                        │               │   │
│  │           │  - Serialization                     │               │   │
│  │           │  - Publishing to Queue               │               │   │
│  │           └──────────────┬───────────────────────┘               │   │
│  └────────────────────────────────────────────────────────────────────┘   │
└────────────────────────────┼──────────────────────────────────────────────┘
                             │
                             ▼
        ┌─────────────────────────────────────────────────┐
        │              Message Queue (Redis Streams)       │
        │                                                  │
        │  Stream: camera_events                           │
        │  Consumer Group: event_processors                │
        │  Features:                                       │
        │    - Persistence                                 │
        │    - Consumer groups                             │
        │    - Acknowledgments                             │
        │    - Pending messages tracking                   │
        └──────────────────────┬──────────────────────────┘
                               │
                               ▼
┌──────────────────────────────────────────────────────────────────────────┐
│                          Worker Layer                                     │
│                                                                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐                │
│  │ Worker 1 │  │ Worker 2 │  │ Worker 3 │  │ Worker N │                │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘                │
│       │             │             │             │                        │
│       └─────────────┴─────────────┴─────────────┘                        │
│                          │                                                │
│                          │  Features:                                    │
│                          │  - Batch processing                           │
│                          │  - Automatic retry                            │
│                          │  - Graceful shutdown                          │
│                          │  - Health monitoring                          │
└──────────────────────────┼──────────────────────────────────────────────┘
                           │
                           ▼
        ┌─────────────────────────────────────────────────┐
        │              Storage Layer (ClickHouse)          │
        │                                                  │
        │  Tables:                                         │
        │    - camera_events (partitioned by month)       │
        │    - camera_events_hourly (materialized view)   │
        │    - camera_events_daily (materialized view)    │
        │    - cameras (metadata)                          │
        │                                                  │
        │  Features:                                       │
        │    - Column-oriented storage                     │
        │    - Automatic partitioning                      │
        │    - TTL policies (90 days)                      │
        │    - Real-time aggregations                      │
        └─────────────────────────────────────────────────┘
```

## Components

### 1. FastAPI Application

**Responsibilities:**
- Accept HTTP requests for event submission
- Validate incoming data using Pydantic models
- Publish events to Redis Stream
- Provide query API for historical data
- Health checks and monitoring

**Key Features:**
- Async/await for non-blocking I/O
- Automatic API documentation (OpenAPI/Swagger)
- Input validation and error handling
- CORS middleware for cross-origin requests

### 2. Redis Streams (Message Queue)

**Responsibilities:**
- Buffer incoming events
- Provide reliable message delivery
- Support multiple consumers
- Track pending messages

**Key Features:**
- Consumer groups for load distribution
- Message acknowledgment
- Persistence to disk
- Stream trimming to manage memory

**Configuration:**
- Stream name: `camera_events`
- Consumer group: `event_processors`
- Max length: 1M messages (approximate)
- Block time: 5 seconds

### 3. Background Workers

**Responsibilities:**
- Consume events from Redis Stream
- Batch events for efficient insertion
- Insert events into ClickHouse
- Handle errors and retries

**Key Features:**
- Configurable batch size
- Time-based and size-based flushing
- Graceful shutdown
- Automatic reconnection

**Processing Flow:**
1. Read events from stream (batch of 100)
2. Accumulate events (up to 1000 or 5 seconds)
3. Bulk insert into ClickHouse
4. Acknowledge messages
5. Repeat

### 4. ClickHouse Database

**Responsibilities:**
- Store historical events
- Provide fast analytical queries
- Auto-aggregate data
- Manage data lifecycle (TTL)

**Schema Design:**

**camera_events** (main table)
- Partitioned by month (`toYYYYMM(date_time)`)
- Ordered by `(date_time, ip_cam, type_log)`
- Indexes on datetime, type, and IP
- 90-day TTL for automatic cleanup

**Materialized Views:**
- `camera_events_hourly`: Hourly aggregations
- `camera_events_daily`: Daily aggregations

## Data Flow

### Event Ingestion Flow

```
1. Camera/Client → POST /api/events/
   └─ Event data in JSON format

2. FastAPI → Validation
   └─ Pydantic model validation
   └─ Type checking, constraints

3. FastAPI → Redis Stream
   └─ Serialize to JSON
   └─ XADD to stream
   └─ Return immediately (async)

4. Worker → Redis Stream
   └─ XREADGROUP to consume
   └─ Batch accumulation

5. Worker → ClickHouse
   └─ Bulk INSERT
   └─ Acknowledge messages
```

### Query Flow

```
1. Client → GET /api/events/?filters
   └─ Query parameters (camera_ip, type, time range)

2. FastAPI → ClickHouse
   └─ Build SQL query with filters
   └─ Execute query

3. ClickHouse → FastAPI
   └─ Return results

4. FastAPI → Client
   └─ JSON response
```

## Scalability

### Horizontal Scaling

**API Layer:**
- Multiple FastAPI instances behind load balancer
- Stateless design enables easy scaling
- Connection pooling to Redis

**Worker Layer:**
- Multiple worker processes
- Consumer groups distribute work
- Each worker has unique consumer name

**Storage Layer:**
- ClickHouse sharding (for extreme scale)
- Read replicas for query load

### Performance Optimizations

1. **Batch Processing**
   - API accepts batch endpoints
   - Workers batch events before insertion
   - Redis pipeline for multiple operations

2. **Connection Pooling**
   - Redis connection pool
   - ClickHouse connection management

3. **Async I/O**
   - Non-blocking operations
   - Concurrent request handling

4. **Database Optimization**
   - Partitioning by time
   - Materialized views for aggregations
   - Appropriate indexes

## Reliability

### Error Handling

1. **API Level**
   - Input validation
   - Rate limiting
   - Circuit breakers (planned)

2. **Queue Level**
   - Message persistence
   - Acknowledgment required
   - Dead letter handling (planned)

3. **Worker Level**
   - Graceful shutdown
   - Batch retry on error
   - Health monitoring

### Monitoring

**Health Checks:**
- `/health`: Basic liveness
- `/health/detailed`: Full dependency check
- `/ready`: Kubernetes readiness
- `/live`: Kubernetes liveness

**Metrics (Planned):**
- Request rate
- Processing latency
- Queue depth
- Error rates
- Database performance

## Security Considerations

**Current:**
- Input validation
- CORS configuration
- Connection security

**Planned:**
- API authentication (JWT, API keys)
- Rate limiting per IP/user
- Encryption in transit (TLS)
- Encryption at rest
- Audit logging

## Technology Choices

### Why FastAPI?
- Modern async framework
- Excellent performance
- Automatic API documentation
- Built-in validation with Pydantic
- Easy to test

### Why Redis Streams?
- Part of Redis (simpler operations)
- Consumer groups for scaling
- Persistence built-in
- Good performance
- Simpler than Kafka for this scale

### Why ClickHouse?
- Optimized for time-series data
- Excellent compression
- Fast analytical queries
- Built-in aggregations
- Easy partitioning and TTL

## Future Enhancements

1. **Phase 2: Production Ready**
   - Prometheus metrics
   - Structured logging
   - Circuit breakers
   - Rate limiting

2. **Phase 3: Scalability**
   - WebSocket for real-time notifications
   - Advanced analytics API
   - Multi-region deployment
   - Sharding strategy

3. **Machine Learning Integration**
   - Anomaly detection
   - Predictive analytics
   - Pattern recognition
