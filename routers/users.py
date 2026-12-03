from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select
from db import SessionDep
from models import Customer, CustomerCreate, CustomerUpdate

router = APIRouter(prefix="/customers", tags=["customers"])
templates = Jinja2Templates(directory="templates")


# CREATE (API JSON)
@router.post("/", response_model=Customer, status_code=status.HTTP_201_CREATED)
def create_customer(customer: CustomerCreate, session: SessionDep):
    new_customer = Customer.model_validate(customer)
    session.add(new_customer)
    session.commit()
    session.refresh(new_customer)
    return new_customer


# CREATE (Formulario HTML)
@router.post("/form")
def create_customer_from_form(
    session: SessionDep,
    nombres: str = Form(..., min_length=2),
    apellidos: str = Form(..., min_length=2),
    cc: str = Form(..., min_length=5),
    telefono: str = Form(..., min_length=7),
    email: str = Form(...),
    direccion: str = Form(..., min_length=4),
    membresia: str = Form(...),
):
    new_customer = Customer(
        nombres=nombres,
        apellidos=apellidos,
        cc=cc,
        telefono=telefono,
        email=email,
        direccion=direccion,
        membresia=membresia,
    )
    session.add(new_customer)
    session.commit()
    return RedirectResponse(url="/customers/", status_code=303)


# FIND - ALL (Negociación de contenido HTML / JSON)
@router.get("/")
def find_all_customers(request: Request, session: SessionDep):
    customers = session.exec(select(Customer)).all()
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return templates.TemplateResponse(
            request=request,
            name="customers.html",
            context={"customers": customers},
        )
    return customers


# FIND - ONE
@router.get("/{customer_id}", response_model=Customer)
def find_one_customer(customer_id: int, session: SessionDep):
    customer_db = session.get(Customer, customer_id)
    if not customer_db:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return customer_db


# UPDATE
@router.patch("/{customer_id}", response_model=Customer)
def update_customer(customer_id: int, new_data: CustomerUpdate, session: SessionDep):
    customer_db = session.get(Customer, customer_id)
    if not customer_db:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    update_dict = new_data.model_dump(exclude_unset=True)
    customer_db.sqlmodel_update(update_dict)
    session.add(customer_db)
    session.commit()
    session.refresh(customer_db)
    return customer_db


# KILL
@router.delete("/{customer_id}")
def delete_customer(customer_id: int, session: SessionDep):
    customer_db = session.get(Customer, customer_id)
    if not customer_db:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    session.delete(customer_db)
    session.commit()
    return {"detail": "Cliente eliminado correctamente"}