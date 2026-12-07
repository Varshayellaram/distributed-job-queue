
import time
import uuid

from app.redis_client import redis_client, QUEUE_NAME
from app.database import SessionLocal
from app.models import Job
from app.redis_client import enqueue_job,move_ready_jobs,schedule_retry,get_job,acknowledge_job,recover_expired_jobs, renew_lease
import threading
from redis.exceptions import RedisError

MAX_ATTEMPTS = 3

def generate_report(job):
    print("Generating report...")

    raise Exception("Temporary service unavailable")


def send_email(job):
    print(f"Sending email to user {job.payload['user_id']}...")
    time.sleep(3)
    print("Email sent successfully!")


def process_image(job):
    print(f"Processing image for user {job.payload['user_id']}...")
    time.sleep(30)
    print("Image processed successfully!")



TASK_HANDLERS = {
    "GENERATE_REPORT": generate_report,
    "SEND_EMAIL": send_email,
    "PROCESS_IMAGE": process_image
}

def execute_task(job):
    handler = TASK_HANDLERS.get(job.task_type.upper())

    if handler is None:
        raise ValueError(f"Unknown task type: {job.task_type}")

    handler(job)

def heartbeat(job_id, stop_event, lease_lost):
    while not stop_event.wait(10):
        try:
            renew_lease(job_id, 30)
            print(f"Lease renewed for job {job_id}")

        except Exception as e:
            print(f"Heartbeat failed for job {job_id}: {e}")
            lease_lost.set()
            break

def process_job(job_id):
    db = SessionLocal()

    try:
        job = db.query(Job).filter(
            Job.job_id == uuid.UUID(job_id)
        ).first()

        if job is None:
            print(f"Job {job_id} not found in PostgreSQL")
            return

        if job.status in ("COMPLETED", "FAILED"):
            print(f"Job {job_id} is already {job.status}. Skipping execution.")

            try:
                acknowledge_job(job_id)
            except RedisError as e:
                print(f"Could not clean up Redis records for {job_id}: {e}")

    
            return

        job.status = "PROCESSING"
        db.commit()

        #multithreading to renew the lease
        stop_event = threading.Event()
        lease_lost = threading.Event()

        heartbeat_thread = threading.Thread(
            target=heartbeat,
            args=(job_id, stop_event, lease_lost)
        )

        heartbeat_thread.start()

        task_error = None

        try:
            execute_task(job)

        except Exception as e:
            task_error=e

        finally:
            stop_event.set()
            heartbeat_thread.join()
        if lease_lost.is_set():
            print(f"Lease lost for job {job_id}. Waiting for recovery.")
            return


        if task_error is not None:
            db.rollback()
            job = db.query(Job).filter(
                Job.job_id == uuid.UUID(job_id)
            ).first()

            if job is None:
                return
            
            job.retry_count+=1
            if job.retry_count <MAX_ATTEMPTS:
                job.status="PENDING"
                
            else:
                job.status = "FAILED"
                
            db.commit()
            if job.status == "FAILED":
                try:
                    acknowledge_job(job_id)
                    print(f"Failed job {job_id} acknowledged")

                except RedisError as e:
                    print(f"Redis acknowledgment failed for FAILED job {job_id}: {e}")

            elif job.status == "PENDING":
                delay = 2 * (2 ** (job.retry_count - 1))

                try:
                    schedule_retry(str(job_id), delay)
                    acknowledge_job(job_id)
                    print(f"Job {job_id} scheduled for retry in {delay} seconds")

                except RedisError as e:
                    print(f"Redis operation failed for job {job_id}: {e}")
                    print("Job remains eligible for recovery through its processing lease.")

            print(f"Job execution failed: {task_error}")
        else:
            job.status = "COMPLETED"
            db.commit()

            try:
                acknowledge_job(job_id)
                print(f"Job {job_id} marked COMPLETED and acknowledged")

            except RedisError as e:
                print(f"Job {job_id} is COMPLETED in PostgreSQL, but Redis acknowledgment failed: {e}")
                print("The job will be reconciled during recovery.")
                    

    finally:
        db.close()
        

def start_worker():
    print("Worker started. Waiting for jobs...")

    while True:
        try:
            move_ready_jobs()
            recover_expired_jobs()
            job_id = get_job()

        except RedisError as e:
            print(f"Redis unavailable: {e}")
            print("Retrying in 5 seconds...")
            time.sleep(5)
            continue

        if job_id is None:
            time.sleep(1)
            continue

        print(f"\nReceived job: {job_id}")

        process_job(job_id)


if __name__ == "__main__":
    start_worker()

