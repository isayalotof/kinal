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

- `CLICKHOUSE_HOST`: ClickHouse server host
- `REDIS_HOST`: Redis server host
- `WORKER_BATCH_SIZE`: Batch size for worker processing
- `WORKER_FLUSH_INTERVAL`: Time interval for flushing events
- `LOG_LEVEL`: Logging level (INFO, DEBUG, etc.)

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

- Queue statistics: `/api/events/queue/stats`
- Event statistics: `/api/events/stats`
- Health status: `/health/detailed`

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

### Production Considerations

1. Use `docker-compose.prod.yml` for production
2. Configure proper CORS origins
3. Set up SSL/TLS termination
4. Enable authentication/authorization
5. Configure backup and recovery
6. Set up monitoring and alerting
7. Tune database parameters for your load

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

### Phase 2 (Planned): Production Ready
- [ ] Advanced indexing and partitioning
- [ ] Connection pooling optimization
- [ ] Circuit breakers and fallbacks
- [ ] Prometheus metrics
- [ ] Structured logging

### Phase 3 (Planned): Scalability
- [ ] Horizontal scaling
- [ ] Load balancing
- [ ] Read replicas
- [ ] Real-time notifications (WebSocket)
- [ ] Advanced analytics API

## Support

For issues and questions, please open an issue on GitHub.
