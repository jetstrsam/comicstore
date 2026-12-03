from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from db import create_tables
import models
from routers import issues, users, buys_router

app = FastAPI(
    title="Maverick Comic Collection V0.2",
    description="An API and Web App designed to manage your inventory at a comic store",
    version="0.2.0",
    lifespan=create_tables,
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

@app.get("/")
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

app.include_router(users.router)
app.include_router(issues.router)
app.include_router(buys_router.router)