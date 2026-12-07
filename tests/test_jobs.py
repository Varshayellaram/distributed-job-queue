
from fastapi.testclient import TestClient
from app.main import app
from app.worker import process_job
import app.worker as worker
from app.database import SessionLocal
from app.models import Job

client = TestClient(app)


def test_get_all_jobs():
    response = client.get("/jobs")
    assert response.status_code == 200

def test_create_job():
    response = client.post(
        "/jobs",
        json={
            "task_type": "SEND_EMAIL",
            "payload": {
                "user_id": "299"
            }
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert "job_id" in data
    assert data["task_type"] == "SEND_EMAIL"
    assert data["status"] == "PENDING"
    assert data["message"] == "Job submitted successfully"

    job_id = data["job_id"]

    get_response = client.get(f"/jobs/{job_id}")

    assert get_response.status_code == 200

    job_data = get_response.json()

    assert job_data["job_id"] == job_id
    assert job_data["task_type"] == "SEND_EMAIL"
    assert job_data["status"] == "PENDING"

def test_get_nonexistent_job():
    fake_job_id = "00000000-0000-0000-0000-000000000001"   #it is valid uuid but not present in database

    response = client.get(f"/jobs/{fake_job_id}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found"

def test_get_job_with_invalid_uuid():
    response = client.get("/jobs/invalid-id")  #invalid id not in the format of the uuid
    assert response.status_code == 422

def test_worker_completes_job(monkeypatch):
    db = SessionLocal()

    job = Job(
        task_type="SEND_EMAIL",
        payload={"user_id": "299"},
        status="PENDING"
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    job_id = str(job.job_id)
    db.close()

    monkeypatch.setattr(worker, "execute_task", lambda job: None)
    monkeypatch.setattr(worker, "acknowledge_job", lambda job_id: None)

    worker.process_job(job_id)

    db = SessionLocal()
    updated_job = db.query(Job).filter(
        Job.job_id == job.job_id
    ).first()

    assert updated_job.status == "COMPLETED"

    db.close()

def test_worker_retries_failed_job(monkeypatch):
    db = SessionLocal()

    job = Job(
        task_type="SEND_EMAIL",
        payload={"user_id": "299"},
        status="PENDING"
    )

    db.add(job)
    db.commit()
    db.refresh(job)

    job_uuid = job.job_id
    job_id = str(job_uuid)
    db.close()

    # Simulate task failure
    def mock_failure(job):
        raise Exception("Temporary service unavailable")

    monkeypatch.setattr(worker, "execute_task", mock_failure)
    monkeypatch.setattr(worker, "schedule_retry", lambda job_id, delay: None)
    monkeypatch.setattr(worker, "acknowledge_job", lambda job_id: None)

    worker.process_job(job_id)

    db = SessionLocal()
    try:
        updated_job = db.query(Job).filter(
            Job.job_id == job_uuid
        ).first()

        assert updated_job.status == "PENDING"
        assert updated_job.retry_count == 1

        db.delete(updated_job)
        db.commit()
    finally:
        db.close()