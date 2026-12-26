
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routes import auth, users, slots, appointments, queue, doctors, admin
from app.api.routes import agenda
from app.api.routes import reviews
from app.api.routes import recommendations
from app.api.routes import notifications

app = FastAPI(title="SmartMed API")

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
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