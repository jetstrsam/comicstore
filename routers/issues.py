from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select
from db import SessionDep
from models import Issue, IssueCreate, IssueUpdate

router = APIRouter(prefix="/issues", tags=["issues"])
templates = Jinja2Templates(directory="templates")


# CREATE (API JSON)
@router.post("/", response_model=Issue, status_code=status.HTTP_201_CREATED)
def create_issue(issue: IssueCreate, session: SessionDep):
    new_issue = Issue.model_validate(issue)
    if new_issue.stock == 0:
        new_issue.esta_activo = False
    session.add(new_issue)
    session.commit()
    session.refresh(new_issue)
    return new_issue


# CREATE (Formulario HTML)
@router.post("/form")
def create_issue_from_form(
    session: SessionDep,
    titulo: str = Form(..., min_length=2),
    editorial: str = Form(..., min_length=2),
    numero: int = Form(..., ge=1),
    precio: float = Form(..., gt=0),
    stock: int = Form(..., ge=0),
    portada_url: str | None = Form(default=None),
):
    clean_url = portada_url.strip() if portada_url and portada_url.strip() else None
    new_issue = Issue(
        titulo=titulo.strip(),
        editorial=editorial.strip(),
        numero=numero,
        precio=precio,
        stock=stock,
        portada_url=clean_url,
        esta_activo=(stock > 0),
    )
    session.add(new_issue)
    session.commit()
    return RedirectResponse(url="/issues/", status_code=303)


# UPDATE (Formulario HTML)
@router.post("/edit/{issue_id}")
def update_issue_from_form(
    issue_id: int,
    session: SessionDep,
    titulo: str = Form(..., min_length=2),
    editorial: str = Form(..., min_length=2),
    numero: int = Form(..., ge=1),
    precio: float = Form(..., gt=0),
    stock: int = Form(..., ge=0),
    portada_url: str | None = Form(default=None),
):
    db_issue = session.get(Issue, issue_id)
    if not db_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found",
        )
    db_issue.titulo = titulo.strip()
    db_issue.editorial = editorial.strip()
    db_issue.numero = numero
    db_issue.precio = precio
    db_issue.stock = stock
    db_issue.esta_activo = stock > 0
    db_issue.portada_url = (
        portada_url.strip() if portada_url and portada_url.strip() else None
    )
    session.add(db_issue)
    session.commit()
    return RedirectResponse(url="/issues/", status_code=303)


# KILL (Formulario HTML - Inactivación lógica)
@router.post("/delete/{issue_id}")
def delete_issue_from_form(issue_id: int, session: SessionDep):
    db_issue = session.get(Issue, issue_id)
    if not db_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found",
        )
    db_issue.esta_activo = False
    session.add(db_issue)
    session.commit()
    return RedirectResponse(url="/issues/", status_code=303)


# FIND - ALL (Con buscador y negociación de contenido HTML / JSON)
@router.get("/")
def get_all_issues(
    request: Request,
    session: SessionDep,
    include_inactive: bool = False,
    q: str | None = None,
):
    statement = select(Issue)
    if not include_inactive:
        statement = statement.where(Issue.esta_activo == True)
    if q:
        statement = statement.where(
            Issue.titulo.ilike(f"%{q}%") | Issue.editorial.ilike(f"%{q}%")
        )
    results = session.exec(statement).all()

    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return templates.TemplateResponse(
            request=request,
            name="issues.html",
            context={"issues": results, "q": q or ""},
        )
    return results


# FIND - ONE
@router.get("/{issue_id}", response_model=Issue)
def get_one_issue(issue_id: int, session: SessionDep):
    statement = select(Issue).where(Issue.id == issue_id)
    issue = session.exec(statement).first()
    if not issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found",
        )
    return issue


# UPDATE (API JSON)
@router.patch("/{issue_id}", response_model=Issue)
def update_issue(issue_id: int, issue: IssueUpdate, session: SessionDep):
    statement = select(Issue).where(Issue.id == issue_id)
    db_issue = session.exec(statement).first()
    if not db_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found",
        )
    issue_data = issue.model_dump(exclude_unset=True)
    db_issue.sqlmodel_update(issue_data)
    if db_issue.stock == 0:
        db_issue.esta_activo = False
    session.add(db_issue)
    session.commit()
    session.refresh(db_issue)
    return db_issue


# KILL (API JSON)
@router.delete("/{issue_id}")
def delete_issue(issue_id: int, session: SessionDep):
    statement = select(Issue).where(Issue.id == issue_id)
    db_issue = session.exec(statement).first()
    if not db_issue:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Issue not found",
        )
    db_issue.esta_activo = False
    session.add(db_issue)
    session.commit()
    return {"detail": "Issue deactivated"}