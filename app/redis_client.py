import redis
import time
import os
from dotenv import load_dotenv

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    decode_responses=True,
    socket_timeout=10,
    socket_connect_timeout=5
)

PICKUP_SCRIPT = """
local job_id = redis.call('RPOP', KEYS[1])

if job_id then
    redis.call('LPUSH', KEYS[2], job_id)
    redis.call('ZADD', KEYS[3], ARGV[1], job_id)
end

return job_id
"""

pickup_job_script = redis_client.register_script(PICKUP_SCRIPT)




QUEUE_NAME = "job_queue"    #stores new jobs that needs execution

def enqueue_job(job_id:str):
    redis_client.lpush(QUEUE_NAME,job_id)

def schedule_retry(job_id,delay):
    retry_time = time.time()+delay   #exponential backoff helps to wait for sometime when job execution failed
    redis_client.zadd(
        "delayed_jobs",     #stores jobs that are scheduled to retry and those time was completed and ready to execute
        {job_id:retry_time}
    )

def move_ready_jobs():
    current_time = time.time()
    ready_jobs = redis_client.zrangebyscore(
        "delayed_jobs",
        min = "-inf",
        max = current_time
    )
    
    for job_id in ready_jobs:
        pipe = redis_client.pipeline()

        pipe.zrem("delayed_jobs",job_id)
        pipe.lpush("job_queue",job_id)
        pipe.execute()  #above two work as single unit so that either two fail or two succeed

def get_job():
    lease_expiry = time.time()+30

    job_id = pickup_job_script(
        keys=["job_queue", "processing_jobs", "processing_leases"],
        args=[lease_expiry]
    )

    return job_id

    
def acknowledge_job(job_id):
    redis_client.lrem("processing_jobs",1,job_id)
    redis_client.zrem("processing_leases",job_id)

def register_lease(job_id, timeout):
    lease_expiry = time.time() + timeout
    redis_client.zadd(
        "processing_leases",   #contains jobs with it timeout time(30) helps in knowing when will job gets expired
        {job_id: lease_expiry}
    )

def recover_expired_jobs():
    current_time = time.time()
    expired_jobs = redis_client.zrangebyscore(
        "processing_leases",
        min = "-inf",
        max = current_time
    )

    for job_id in expired_jobs:
        pipe = redis_client.pipeline()
        pipe.lrem("processing_jobs",1,job_id)
        pipe.zrem("processing_leases",job_id)

        pipe.lpush("job_queue",job_id)  #pushed to execute again
        pipe.execute()  #above two work as single unit so that either two fail or two succeed


def renew_lease(job_id,timeout):  #helps stop processing of jobs just bcoz fixed 30sec timeout
    new_lease = time.time()+timeout    #validity period for a processing job
    redis_client.zadd(
        "processing_leases",
        {job_id:new_lease}
    )