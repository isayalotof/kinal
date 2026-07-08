# Surveillance Event System

Event-driven surveillance system for processing camera events with high throughput and low latency.

## Features

- **High Performance**: 5K+ events/sec throughput, <50ms API latency
- **Scalable Architecture**: Event-driven design with Redis Streams message queue
- **Real-time Processing**: Asynchronous event processing with background workers
- **Efficient Storage**: ClickHouse for high-performance time-series data
- **Production Ready**: Health checks, monitoring, and Docker deployment

## Architecture

```
┌─────────────┐      ┌──────────────┐      ┌─────────────┐      ┌─────────────┐
│   Cameras   │─────▶│  FastAPI API │─────▶│ Redis Stream│─────▶│   Worker    │
└─────────────┘      └──────────────┘      └─────────────┘      └─────────────┘
                                                                         │
                                                                         ▼
                                                                  ┌─────────────┐
                                                                  │ ClickHouse  │
                                                                  └─────────────┘
```

## Quick Start

### Prerequisites

- Docker & Docker Compose
- Python 3.11+ (for local development)
- Make (optional, for convenience commands)

### Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd kinal
```

2. Create environment file:
```bash
cp .env.example .env
# Edit .env with your configuration if needed
```

3. Start services:
```bash
make up
# or
docker-compose up -d
```

4. Check service health:
```bash
make health
# or
curl http://localhost:8000/health/detailed
```

5. Access API documentation:
```
http://localhost:8000/api/docs
```

## Usage

### Submit Single Event

```bash
curl -X POST "http://localhost:8000/api/events/" \
  -H "Content-Type: application/json" \
  -d '{
    "date_time": "2024-01-15T10:30:00",
    "type_log": "LINE_CROSS",
    "ip_cam": "192.168.1.100",
    "zone": "entrance",
    "in": 5,
    "out": 3,
    "direction": "in",
    "type_object": ["PERSON", "CAR"]
  }'
```

### Submit Batch of Events

```bash
curl -X POST "http://localhost:8000/api/events/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "events": [
      {
        "date_time": "2024-01-15T10:30:00",
        "type_log": "LINE_CROSS",
        "ip_cam": "192.168.1.100",
        "zone": "entrance",
        "in": 5,
        "out": 3,
        "direction": "in",
        "type_object": ["PERSON"]
      },
      {
        "date_time": "2024-01-15T10:31:00",
        "type_log": "ZONE_CHECK",
        "ip_cam": "192.168.1.101",
        "from": 1,
        "to": 2
      }
    ]
  }'
```

### Query Events

```bash
# Get recent events
curl "http://localhost:8000/api/events/?limit=10"

# Filter by camera IP
curl "http://localhost:8000/api/events/?camera_ip=192.168.1.100"

# Filter by event type and time range
curl "http://localhost:8000/api/events/?event_type=LINE_CROSS&start_time=2024-01-15T00:00:00"
```

### Get Statistics

```bash
# Event statistics
curl "http://localhost:8000/api/events/stats"

# Queue statistics
curl "http://localhost:8000/api/events/queue/stats"
```

## Event Types

### LINE_CROSS
Line crossing detection with in/out counters:
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "LINE_CROSS",
  "ip_cam": "192.168.1.100",
  "zone": "entrance",
  "in": 5,
  "out": 3,
  "direction": "in",
  "type_object": ["PERSON", "CAR"]
}
```

### ZONE_CHECK
Zone occupancy or transition:
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "ZONE_CHECK",
  "ip_cam": "192.168.1.100",
  "from": 1,
  "to": 2,
  "objects": "{\"count\": 5}"
}
```

### CLUSTER_CHECK
Crowd detection:
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "CLUSTER_CHECK",
  "ip_cam": "192.168.1.100",
  "zone": "main_hall",
  "objects": "{\"density\": 0.8}"
}
```

### OBJECTS_COUNTER
Object counting:
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "OBJECTS_COUNTER",
  "ip_cam": "192.168.1.100",
  "zone": "parking",
  "type_object": ["CAR", "TRUCK"]
}
```

## Development

### Local Setup

1. Install dependencies:
```bash
make install
# or
pip install -r requirements.txt
```

2. Run tests:
```bash
make test
# or
pytest tests/ -v
```

3. Format code:
```bash
make format
```

4. Lint code:
```bash
make lint
```

### Project Structure

```
kinal/
├── app/
│   ├── api/           # API endpoints
│   ├── core/          # Core configuration and clients
│   ├── models/        # Pydantic models
│   ├── services/      # Business logic
│   ├── workers/       # Background workers
│   └── main.py        # Application entry point
├── docker/            # Docker configuration
├── tests/             # Test suite
├── scripts/           # Utility scripts
└── docs/              # Documentation
```

## Configuration

Key environment variables (see `.env.example`):

- `CLICKHOUSE_HOST` / `CLICKHOUSE_PORT`: ClickHouse server (HTTP interface, default port 8123)
- `REDIS_HOST` / `REDIS_PASSWORD`: Redis server
- `API_KEY`: when set, all `/api` endpoints require the `X-API-Key` header (set it in production!); empty means auth disabled
- `CORS_ORIGINS`: comma-separated allowed origins; empty disables CORS
- `LOG_LEVEL` / `LOG_FORMAT`: logging level and format (`text` or `json`)
- `WORKER_BATCH_SIZE` / `WORKER_FLUSH_INTERVAL`: worker batching
- `WORKER_MAX_RETRIES`: failed deliveries before an event is moved to the dead-letter stream
- `WORKER_CLAIM_MIN_IDLE_MS`: idle time before stuck pending messages are reclaimed

### Reliability semantics

Events are acknowledged in Redis only after a successful ClickHouse insert.
If a worker dies or an insert fails, unacknowledged messages are reclaimed by
any live worker after `WORKER_CLAIM_MIN_IDLE_MS`. After `WORKER_MAX_RETRIES`
failed deliveries (or on malformed payloads) events are moved to the
dead-letter stream (`REDIS_DEAD_LETTER_STREAM`, default `camera_events_dlq`)
for inspection.

## Performance

### Expected Metrics

- **Throughput**: 5K+ events/second
- **API Latency**: p95 < 50ms, p99 < 100ms
- **Storage**: Auto-partitioning by month, 90-day TTL
- **Uptime**: 99.9%+ availability

### Optimization Tips

1. Adjust `WORKER_BATCH_SIZE` for optimal throughput
2. Increase worker concurrency for higher loads
3. Use batch endpoints for bulk ingestion
4. Monitor queue depth and adjust workers accordingly

## Monitoring

### Health Checks

```bash
# Basic health
curl http://localhost:8000/health

# Detailed health with dependencies
curl http://localhost:8000/health/detailed

# Kubernetes-style probes
curl http://localhost:8000/ready
curl http://localhost:8000/live
```

### Metrics

- Prometheus metrics (API): `GET /metrics` — request counts/latency, published events
- Prometheus metrics (worker): port `9091` (`WORKER_METRICS_PORT`) — processed/failed/dead-lettered events, flush latency
- Queue statistics: `/api/events/queue/stats`
- Event statistics: `/api/events/stats`
- Health status: `/health/detailed` (returns 503 when a dependency is down)

### Logs

```bash
# All services
make logs

# Specific service
make logs-api
make logs-worker
make logs-clickhouse
```

## Deployment

### Docker Compose (Development/Staging)

```bash
docker-compose up -d
```

### Docker Compose (Production)

1. Create `.env` with production values:

```bash
APP_ENV=production
DEBUG=false
LOG_FORMAT=json
API_KEY=<strong-random-secret>
CLICKHOUSE_PASSWORD=<strong-random-secret>
REDIS_PASSWORD=<strong-random-secret>
```

2. Start the stack:

```bash
make up-prod
# or
docker compose -f docker-compose.prod.yml up -d --build
```

The production compose file runs uvicorn with multiple workers and no
reload, does not expose ClickHouse/Redis on the host, requires passwords
for both, enables JSON logging, trusts reverse-proxy forwarding headers,
aggregates Prometheus metrics across worker processes
(`PROMETHEUS_MULTIPROC_DIR`), and sets restart policies, healthchecks and
memory limits for every service. In production mode the OpenAPI docs
(`/api/docs`) are disabled.

### Remaining considerations for your environment

1. Set up SSL/TLS termination (reverse proxy such as nginx/traefik)
2. Configure backup and recovery for the ClickHouse volume
3. Point Prometheus at `api:8000/metrics` and `worker:9091`
4. Tune database parameters for your load

## Troubleshooting

### Services not starting

```bash
# Check service status
make ps

# Check logs
make logs

# Restart services
make restart
```

### Worker not processing events

```bash
# Check worker logs
make logs-worker

# Check queue statistics
make queue-stats

# Verify Redis connection
make shell-redis
# Then: XINFO STREAM camera_events
```

### Database connection issues

```bash
# Check ClickHouse logs
make logs-clickhouse

# Test connection
make shell-clickhouse
# Then: SELECT 1
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting
5. Submit a pull request

## License

[Your License Here]

## Roadmap

See `docs/roadmap.md` for detailed development roadmap and future features.

### Phase 1 (Completed): MVP
- ✅ Basic event ingestion API
- ✅ Redis Streams message queue
- ✅ ClickHouse storage
- ✅ Background worker processing
- ✅ Health checks and monitoring

### Phase 2 (Completed): Production Ready
- ✅ Parameterized queries (SQL injection protection)
- ✅ API key authentication
- ✅ Prometheus metrics (API + worker)
- ✅ Structured JSON logging
- ✅ Dead-letter queue and pending message reclaim
- ✅ Production Docker Compose configuration
- ✅ CI pipeline (lint, tests, Docker build)

### Phase 3 (Planned): Scalability
- [ ] Horizontal scaling
- [ ] Load balancing
- [ ] Read replicas
- [ ] Real-time notifications (WebSocket)
- [ ] Advanced analytics API

## Support

For issues and questions, please open an issue on GitHub.
