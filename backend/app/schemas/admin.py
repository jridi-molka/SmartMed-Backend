from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole
from app.schemas.doctor import DoctorCreate

class AdminUserOut(BaseModel):
    """Ce que voit l'admin : l'email, jamais le mot de passe chiffré."""

    id: int
    name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime
    upcoming_appointments: int = 0

    model_config = ConfigDict(from_attributes=True)


class AdminUserListOut(BaseModel):
    items: list[AdminUserOut]
    total: int


class AdminUserUpdate(BaseModel):
    is_active: bool


class AdminDoctorCreate(DoctorCreate):
    """Création d'un compte médecin par l'admin : compte + profil en une fois."""

    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # mot de passe temporaire


class AdminDoctorUpdate(BaseModel):
    is_verified: bool


class AdminDoctorOut(BaseModel):
    id: int
    user_id: int
    name: str
    email: EmailStr
    specialty: str
    city: str | None = None
    is_verified: bool
    is_active: bool


class AdminDoctorListOut(BaseModel):
    items: list[AdminDoctorOut]
    total: int