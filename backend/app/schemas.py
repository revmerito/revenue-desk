from pydantic import BaseModel, EmailStr, Field


class SignupIn(BaseModel):
    org_name: str = Field(min_length=2, max_length=200)
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    role: str
    hotel_ids: list[int] = []


class MemberPatch(BaseModel):
    name: str | None = None
    role: str | None = None
    hotel_ids: list[int] | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=200)


class HotelIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    city: str = Field(min_length=2, max_length=200)
    template: str = "aravali"


class HotelPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    city: str | None = Field(default=None, min_length=2, max_length=200)
    kind: str | None = None
    floor: int | None = Field(default=None, ge=500)
    ceil: int | None = Field(default=None, ge=500)


class RateIn(BaseModel):
    rate: int


class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    arr: str
    nights: int = Field(ge=1, le=5)
    rooms: int = Field(ge=1)
    rate: int = Field(ge=0)
    fnb: int = Field(ge=0)


class ReplyIn(BaseModel):
    reply: str = Field(min_length=1, max_length=4000)


class OtaPatch(BaseModel):
    done: bool
