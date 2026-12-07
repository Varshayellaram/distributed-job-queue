# Distributed Job Queue System

A distributed asynchronous job processing system built using Python, FastAPI, PostgreSQL, Redis, and Docker.

## Overview

The Distributed Job Queue System is designed to accept, queue, and process background jobs asynchronously.

Instead of executing long-running tasks during an API request, the system separates request handling from task execution using Redis and independent background workers.

PostgreSQL stores job information and execution status, while Redis manages job delivery to workers.


## Architecture

```mermaid
flowchart TD
    A[Client] -->|Submit Job| B[FastAPI]
    B -->|Store Job Details| C[(PostgreSQL)]
    B -->|Enqueue Job ID| D[(Redis Queue)]
    D -->|Deliver Job ID| E[Background Worker]
    E -->|Fetch Job Details| C
    E -->|Execute Task| F[Task Handler]
    F -->|Update Job Status| C
    A -->|Check Job Status| B
    B -->|Return Job Status| A
```


## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FastAPI | REST API development |
| PostgreSQL | Persistent job metadata and status storage |
| SQLAlchemy | Database interaction and ORM |
| Redis | Job queue, delayed retries and processing coordination |
| Docker | Application containerization |
| Docker Compose | Multi-container orchestration |
| Pytest | Automated testing |



## Key Features

- **Asynchronous Job Processing:** Submit jobs through REST APIs and execute them independently using background workers.
- **Persistent Job Storage:** Store job details, payloads, execution status and retry counts in PostgreSQL.
- **Redis-Based Job Queue:** Use Redis to manage job delivery between the API and background workers.
- **Atomic Job Pickup:** Use Redis Lua scripting to coordinate job pickup and processing registration.
- **Automatic Retry Mechanism:** Retry failed jobs with exponential backoff.
- **Lease-Based Recovery:** Track active jobs using processing leases and heartbeat renewal to detect abandoned jobs.
- **Job Status Tracking:** Track job lifecycle states such as PENDING, PROCESSING, COMPLETED and FAILED.
- **Automated Testing:** Test API endpoints and worker execution using Pytest.
- **Containerized Environment:** Run the API, workers, PostgreSQL and Redis using Docker Compose.


## Getting Started

### Prerequisites

- Python 3.12+
- Docker Desktop
- Git

### 1. Clone the repository

```bash
git clone https://github.com/Varshayellaram/distributed-job-queue.git
cd distributed-job-queue
```

### 2. Configure environment variables

Create a `.env` file in the project root using `.env.example` as a template.

Set your own PostgreSQL password in the `.env` file.

### 3. Start the application

Run:

```bash
docker compose up --build -d
```

This starts the following services:

- FastAPI application
- Background worker
- PostgreSQL database
- Redis server

### 4. Access the API

Open the interactive API documentation:

http://localhost:8000/docs

### 5. Stop the application

Run:

```bash
docker compose down
```

The PostgreSQL data volume is preserved when using this command.


## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/jobs` | Submit a new background job |
| GET | `/jobs` | Retrieve all submitted jobs |
| GET | `/jobs/{job_id}` | Retrieve a specific job by ID |

### Example: Submit a job

**Request:**

```json
{
  "task_type": "GENERATE_REPORT",
  "payload": {
    "report_type": "monthly"
  }
}
```

**Response:**

```json
{
  "job_id": "generated-job-uuid",
  "task_type": "GENERATE_REPORT",
  "status": "PENDING",
  "message": "Job submitted successfully"
}
```

The job is queued for asynchronous execution. Its status can be checked using the GET endpoint.


## Testing

The project includes automated tests using Pytest and FastAPI TestClient.

The test suite covers:

- Retrieving all jobs
- Creating a job and retrieving it
- Handling jobs that do not exist
- Validating invalid job IDs
- Successful worker execution
- Retrying failed jobs

Run the tests using:

```bash
pytest -v
```


## Design Considerations and Limitations

- PostgreSQL acts as the persistent source of truth for job metadata and status.
- Redis handles job delivery and processing coordination.
- The system provides at-least-once processing behavior. A job may execute more than once during failure recovery.
- Task handlers should be designed to be idempotent to reduce the impact of duplicate execution. Application-level idempotency is not yet implemented.
- The current test suite uses external PostgreSQL and Redis services rather than isolated test containers or an in-memory test database.

## Benchmark Results

A small local benchmark was conducted to compare job-processing throughput with one worker and two concurrent workers.

### Test configuration
- Task type: `SEND_EMAIL` (simulated; no actual emails sent)
- Number of jobs per run: 10
- Simulated task execution time: 3 seconds per job
- Infrastructure: Docker Compose
- Backend: FastAPI, PostgreSQL, Redis
- Measurement: End-to-end time from job submission until all submitted jobs reached `COMPLETED`

### Results

| Configuration | Jobs Completed | Elapsed Time | Throughput |
|---|---:|---:|---:|
| 1 worker | 10/10 | 32.88 s | 0.30 jobs/sec |
| 2 workers | 10/10 | 19.26 s | 0.52 jobs/sec |

Adding a second worker improved measured throughput by approximately **70.7%** and reduced elapsed time by approximately **41.4%**.

### Notes
- Results are from a small local benchmark and are not production performance guarantees.
- Measurements include API submission and status polling overhead, in addition to task execution.
- The task handler simulates email processing using a fixed delay; it does not send real emails.
- Results may vary with machine resources and system load.