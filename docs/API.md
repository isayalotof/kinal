# API Documentation

## Base URL

```
http://localhost:8000
```

## Interactive Documentation

- Swagger UI: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc
- OpenAPI Schema: http://localhost:8000/api/openapi.json

## Endpoints

### Health & Status

#### GET /health

Basic health check.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00.000Z",
  "service": "surveillance-system",
  "environment": "development"
}
```

#### GET /health/detailed

Detailed health check with all dependencies.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00.000Z",
  "service": "surveillance-system",
  "environment": "development",
  "dependencies": {
    "clickhouse": {
      "status": "healthy",
      "host": "clickhouse",
      "port": 9000
    },
    "redis": {
      "status": "healthy",
      "host": "redis",
      "port": 6379,
      "stream_length": 1234,
      "pending_messages": 0
    }
  }
}
```

### Events

#### POST /api/events/

Submit a single camera event.

**Request Body:**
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

**Response:**
```json
{
  "success": true,
  "message": "Event queued for processing",
  "event_count": 1,
  "processing_time_ms": 2.5
}
```

**Event Types:**

1. **LINE_CROSS** - Line crossing detection
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "LINE_CROSS",
  "ip_cam": "192.168.1.100",
  "zone": "entrance",
  "in": 5,
  "out": 3,
  "direction": "in",
  "type_object": ["PERSON"]
}
```

2. **ZONE_CHECK** - Zone occupancy check
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "ZONE_CHECK",
  "ip_cam": "192.168.1.100",
  "from": 1,
  "to": 2,
  "objects": "{\"count\": 10}"
}
```

3. **CLUSTER_CHECK** - Crowd/cluster detection
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "CLUSTER_CHECK",
  "ip_cam": "192.168.1.100",
  "zone": "main_hall",
  "objects": "{\"density\": 0.8}"
}
```

4. **OBJECTS_COUNTER** - Object counting
```json
{
  "date_time": "2024-01-15T10:30:00",
  "type_log": "OBJECTS_COUNTER",
  "ip_cam": "192.168.1.100",
  "zone": "parking",
  "type_object": ["CAR", "TRUCK"]
}
```

#### POST /api/events/batch

Submit multiple events in a batch.

**Request Body:**
```json
{
  "events": [
    {
      "date_time": "2024-01-15T10:30:00",
      "type_log": "LINE_CROSS",
      "ip_cam": "192.168.1.100",
      "zone": "entrance",
      "in": 5,
      "out": 3
    },
    {
      "date_time": "2024-01-15T10:31:00",
      "type_log": "ZONE_CHECK",
      "ip_cam": "192.168.1.101",
      "from": 1,
      "to": 2
    }
  ]
}
```

**Response:**
```json
{
  "success": true,
  "message": "Batch of 2 events queued for processing",
  "event_count": 2,
  "processing_time_ms": 5.2
}
```

**Limits:**
- Maximum batch size: 10,000 events
- Recommended batch size: 100-1000 events

#### GET /api/events/

Query historical events with filters.

**Query Parameters:**
- `limit` (int, default=100, max=1000): Number of events to return
- `offset` (int, default=0): Number of events to skip
- `camera_ip` (string, optional): Filter by camera IP
- `event_type` (string, optional): Filter by event type
- `start_time` (ISO datetime, optional): Start of time range
- `end_time` (ISO datetime, optional): End of time range

**Example:**
```
GET /api/events/?camera_ip=192.168.1.100&event_type=LINE_CROSS&limit=10
```

**Response:**
```json
{
  "events": [
    {
      "event_id": "123e4567-e89b-12d3-a456-426614174000",
      "date_time": "2024-01-15T10:30:00",
      "type_log": "LINE_CROSS",
      "ip_cam": "192.168.1.100",
      "zone": "entrance",
      "in_count": 5,
      "out_count": 3,
      "direction": "in",
      "type_object": ["PERSON"],
      "processed_at": "2024-01-15T10:30:01"
    }
  ],
  "count": 1,
  "limit": 10,
  "offset": 0
}
```

#### GET /api/events/stats

Get event statistics.

**Query Parameters:**
- `start_time` (ISO datetime, optional): Start of time range
- `end_time` (ISO datetime, optional): End of time range
- `camera_ip` (string, optional): Filter by camera IP

**Example:**
```
GET /api/events/stats?start_time=2024-01-15T00:00:00
```

**Response:**
```json
{
  "total_events": 12345,
  "unique_cameras": 10,
  "first_event": "2024-01-15T00:00:00",
  "last_event": "2024-01-15T23:59:59",
  "events_by_type": [
    ["LINE_CROSS", 5000],
    ["ZONE_CHECK", 3000],
    ["CLUSTER_CHECK", 2345],
    ["OBJECTS_COUNTER", 2000]
  ]
}
```

#### GET /api/events/queue/stats

Get queue statistics.

**Response:**
```json
{
  "stream_length": 1234,
  "pending_messages": 0,
  "last_generated_id": "1705318200000-0",
  "groups": 1
}
```

## Error Responses

### 400 Bad Request

Invalid input data.

```json
{
  "detail": [
    {
      "loc": ["body", "type_log"],
      "msg": "value is not a valid enumeration member",
      "type": "type_error.enum"
    }
  ]
}
```

### 500 Internal Server Error

Server error.

```json
{
  "detail": "Internal server error message"
}
```

### 503 Service Unavailable

Service dependencies are unhealthy.

```json
{
  "status": "not ready",
  "error": "ClickHouse connection failed"
}
```

## Rate Limiting

Currently not implemented. Planned for Phase 2.

## Authentication

Currently not required. Planned for Phase 2:
- API Key authentication
- JWT tokens
- Role-based access control

## Code Examples

### Python (httpx)

```python
import httpx
from datetime import datetime

async def submit_event():
    event = {
        "date_time": datetime.utcnow().isoformat(),
        "type_log": "LINE_CROSS",
        "ip_cam": "192.168.1.100",
        "zone": "entrance",
        "in": 5,
        "out": 3
    }

    async with httpx.AsyncClient() as client:
        response = await client.post(
            "http://localhost:8000/api/events/",
            json=event
        )
        return response.json()
```

### Python (requests)

```python
import requests
from datetime import datetime

event = {
    "date_time": datetime.utcnow().isoformat(),
    "type_log": "LINE_CROSS",
    "ip_cam": "192.168.1.100",
    "zone": "entrance",
    "in": 5,
    "out": 3
}

response = requests.post(
    "http://localhost:8000/api/events/",
    json=event
)
print(response.json())
```

### cURL

```bash
curl -X POST "http://localhost:8000/api/events/" \
  -H "Content-Type: application/json" \
  -d '{
    "date_time": "2024-01-15T10:30:00",
    "type_log": "LINE_CROSS",
    "ip_cam": "192.168.1.100",
    "zone": "entrance",
    "in": 5,
    "out": 3
  }'
```

### JavaScript (fetch)

```javascript
const event = {
  date_time: new Date().toISOString(),
  type_log: "LINE_CROSS",
  ip_cam: "192.168.1.100",
  zone: "entrance",
  in: 5,
  out: 3
};

fetch("http://localhost:8000/api/events/", {
  method: "POST",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify(event)
})
  .then(response => response.json())
  .then(data => console.log(data));
```

## Best Practices

1. **Use batch endpoints** for high-volume ingestion (100-1000 events per batch)
2. **Include timestamp** in ISO format or Unix timestamp
3. **Validate data** before sending to avoid errors
4. **Handle errors** gracefully with retry logic
5. **Monitor queue stats** to ensure events are being processed
6. **Use appropriate event types** for your use case
7. **Filter queries** to reduce response size and improve performance
