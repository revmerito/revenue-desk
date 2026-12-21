from typing import Literal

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
    kind: str = ""
    timezone: str = "Asia/Kolkata"
    staah_max_id: str | None = Field(default=None, max_length=40)
    staah_property_id: str | None = Field(default=None, max_length=40)


class HotelPatch(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    city: str | None = Field(default=None, min_length=2, max_length=200)
    kind: str | None = None
    timezone: str | None = None
    floor: int | None = Field(default=None, ge=0)
    ceiling: int | None = Field(default=None, ge=0)
    staah_max_id: str | None = Field(default=None, max_length=40)
    staah_property_id: str | None = Field(default=None, max_length=40)
    staah_propid: str | None = Field(default=None, max_length=500)


class RoomPatch(BaseModel):
    count: int | None = Field(default=None, ge=0, le=5000)
    active: bool | None = None


class ChannelPatch(BaseModel):
    commission_pct: float | None = Field(default=None, ge=0, le=0.6)
    gst_on_commission: bool | None = None
    clear_commission: bool = False


class BudgetRow(BaseModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    occ: float | None = Field(default=None, ge=0, le=1)
    adr: float | None = Field(default=None, ge=0)


class EventIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    date_from: str
    date_to: str
    impact: Literal["low", "med", "high"] = "med"


class StaahIn(BaseModel):
    mode: Literal["web", "partner"]
    # web: pasted from a logged-in STAAH session (test only)
    token: str | None = Field(default=None, max_length=8000)
    propid: str | None = Field(default=None, max_length=500)
    property_auth_key: str | None = Field(default=None, max_length=2000)
    # partner: Third Party Partner API credentials
    client_id: str | None = Field(default=None, max_length=500)
    client_secret: str | None = Field(default=None, max_length=2000)


class StaahWebLoginIn(BaseModel):
    property_id: str = Field(default="", max_length=120)  # blank for a group/superadmin login
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=400)
    # a reCAPTCHA token the browser produced, if the login page can supply one
    captcha: str | None = Field(default=None, max_length=4000)


class StaahWebOtpIn(BaseModel):
    otp: str = Field(min_length=1, max_length=20)
    otp_token: str = Field(min_length=1, max_length=8000)
    # STAAH returns propid on login; carry it to the OTP step
    propid: str | None = Field(default=None, max_length=500)
    property_auth_key: str | None = Field(default=None, max_length=2000)


class StaahImportRow(BaseModel):
    max_id: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)
    city: str | None = Field(default=None, max_length=200)
    propid: str | None = Field(default=None, max_length=500)


class StaahImportIn(BaseModel):
    properties: list[StaahImportRow] = Field(min_length=1)


class SyncIn(BaseModel):
    kinds: list[Literal["setup", "ari", "bookings", "sweep", "history", "snapshot"]] = ["setup", "ari", "bookings"]
    history_months: int = Field(default=0, ge=0, le=36)
