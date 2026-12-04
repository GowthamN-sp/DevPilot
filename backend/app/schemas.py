from pydantic import BaseModel, EmailStr, Field, HttpUrl, ConfigDict, field_validator
from typing import Literal

class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=10, max_length=72)

    @field_validator("password")
    @classmethod
    def bounded_password(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password exceeds bcrypt byte limit")
        return value

class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)

class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    model_config = ConfigDict(from_attributes=True)

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)

class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    model_config = ConfigDict(from_attributes=True)

class ServiceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    service_type: Literal["frontend", "api", "database", "worker", "external"] = "api"
    url: str = Field(min_length=8, max_length=2048)
    dependency: str = Field(default="", max_length=120)

class ServiceOut(BaseModel):
    read_only: bool = False
    simulated: bool = False
    stale: bool = True
    id: int
    project_id: int
    name: str
    service_type: str
    url: str
    dependency: str
    enabled: bool
    status: str
    response_ms: float | None
    last_checked_at: str | None
