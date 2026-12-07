
from fastapi import FastAPI,Depends,HTTPException       #helps creating the api endpoints
from pydantic import BaseModel     #helps to tell the structure of the request we got from client
from typing import Any
import uuid               #helps getting unique job id for each job
from app.database import get_db,create_tables
from sqlalchemy.orm import Session
from app.models import Job
from app.redis_client import enqueue_job
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    yield

app = FastAPI(lifespan=lifespan)

class JobRequest(BaseModel):
    task_type: str
    payload: dict[str, Any]

@app.post("/jobs")
def request_job(job: JobRequest,db:Session = Depends(get_db)):
    
    new_job = Job(
        task_type = job.task_type,
        payload = job.payload,
        status = "PENDING"
    )

    db.add(new_job)   #stages the jobs to update in databse
    db.commit()     #makes permanently storing current data in db

    
    db.refresh(new_job)   #reloads the saved object's values from postgresql

    enqueue_job(str(new_job.job_id))

    return {
        "job_id":new_job.job_id,
        "task_type":job.task_type,
        "status":new_job.status,
        "message":"Job submitted successfully"
    }


@app.get("/jobs")
def get_jobs(db: Session = Depends(get_db)):
    jobs = db.query(Job).all()
    return jobs


#Depends() will declare the dependancy of session so that fast api automatically calls this get_db function to create a session

@app.get("/jobs/{job_id}")
def response_a_job(job_id:uuid.UUID,db:Session = Depends(get_db)):
    job = db.query(Job).filter(Job.job_id==job_id).first()
    if job is None:
        raise HTTPException(status_code=404,detail="Job not found")
    return job
