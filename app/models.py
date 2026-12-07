from sqlalchemy import Column, String, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base
import uuid

class Job(Base):
    __tablename__ = "jobs"
    job_id = Column(UUID(as_uuid=True),primary_key=True,default = uuid.uuid4)
    task_type = Column(String(100))
    payload = Column(JSONB)
    status = Column(String(20))
    retry_count = Column(Integer,default=0)

