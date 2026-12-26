
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import settings
from app.core.rate_limit import limiter
from app.api.routes import auth, users, slots, appointments, queue, doctors, admin
from app.api.routes import agenda
from app.api.routes import reviews
from app.api.routes import recommendations
from app.api.routes import notifications

app = FastAPI(title="SmartMed API")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(slots.router)
app.include_router(appointments.router) 
app.include_router(agenda.router)
app.include_router(queue.router)
app.include_router(doctors.router)
app.include_router(reviews.router)
app.include_router(admin.router)
app.include_router(recommendations.router)
app.include_router(notifications.router)

@app.get("/")
def accueil():
    return {"message": "Bienvenue dans SmartMed !"}