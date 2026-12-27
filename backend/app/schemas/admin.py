from datetime import datetime, date

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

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


class AdminReviewOut(BaseModel):
    """Un avis tel que le voit l'admin : avec ce que l'IA a détecté."""

    id: int
    doctor_id: int
    patient_id: int
    patient_name: str
    rating: int
    comment: str | None
    sentiment: str | None
    sentiment_score: float | None
    themes: list[str] | None
    method: str | None
    hidden: bool
    hidden_reason: str | None
    contradiction: bool  # le sentiment de l'IA contredit la note
    created_at: datetime


class AdminReviewListOut(BaseModel):
    items: list[AdminReviewOut]
    total: int


class AdminReviewUpdate(BaseModel):
    hidden: bool
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def reason_required_to_hide(self):
        if self.reason is not None:
            self.reason = self.reason.strip() or None
        if self.hidden and not self.reason:
            raise ValueError("A reason is required to hide a review")
        return self
class AppointmentsPerDayOut(BaseModel):
    date: date
    count: int


class TopSpecialtyOut(BaseModel):
    specialty: str
    count: int


class WaitPredictionStatsOut(BaseModel):
    pairs: int
    mae_model: float | None
    mae_formula: float | None


class AdminStatsOut(BaseModel):
    users_by_role: dict[str, int]
    appointments_by_status: dict[str, int]
    no_show_rate: float
    avg_rating: float | None
    wait_prediction: WaitPredictionStatsOut
    appointments_per_day: list[AppointmentsPerDayOut]
    top_specialties: list[TopSpecialtyOut]
