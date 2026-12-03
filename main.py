from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import select
from db import SessionDep, create_tables
import models
from models import Buys, Customer, Issue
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
def home(request: Request, session: SessionDep):
    total_issues = len(session.exec(select(Issue).where(Issue.esta_activo == True)).all())
    total_customers = len(session.exec(select(Customer)).all())
    total_buys = len(session.exec(select(Buys)).all())
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "total_issues": total_issues,
            "total_customers": total_customers,
            "total_buys": total_buys,
        },
    )


app.include_router(users.router)
app.include_router(issues.router)
app.include_router(buys_router.router)