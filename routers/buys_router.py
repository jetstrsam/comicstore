from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select
from db import SessionDep
from models import Buy, BuyCreate, BuyItem, Buys, BuysIssueLink, Customer, Issue

router = APIRouter(prefix="/buys", tags=["Buys"])
templates = Jinja2Templates(directory="templates")


def _build_buys_view_data(session: SessionDep):
    buys_list = session.exec(select(Buys)).all()
    view_rows = []
    for buy in buys_list:
        customer = session.get(Customer, buy.customer_id)
        links = session.exec(
            select(BuysIssueLink).where(BuysIssueLink.buys_id == buy.id)
        ).all()
        partes = []
        for link in links:
            issue = session.get(Issue, link.issue_id)
            titulo = (
                f"{issue.titulo} #{issue.numero or 1}"
                if issue
                else f"Cómic #{link.issue_id}"
            )
            partes.append(f"{titulo} (x{link.cantidad})")
        view_rows.append(
            {
                "id": buy.id,
                "customer_id": buy.customer_id,
                "customer_name": (
                    f"{customer.nombres} {customer.apellidos}"
                    if customer
                    else f"Cliente #{buy.customer_id}"
                ),
                "items_summary": ", ".join(partes) if partes else "Sin detalle",
                "fecha": buy.fecha.strftime("%Y-%m-%d %H:%M") if buy.fecha else "",
                "total": buy.total,
            }
        )
    return view_rows


# CREATE (API JSON)
@router.post("/", response_model=Buy, status_code=status.HTTP_201_CREATED)
def create_buy(tx_data: BuyCreate, session: SessionDep):
    customer = session.get(Customer, tx_data.customer_id)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cliente con ID {tx_data.customer_id} no encontrado",
        )

    if not tx_data.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La compra debe incluir al menos un cómic",
        )

    # Validar disponibilidad y stock suficiente antes de descontar inventario
    items_validados: list[tuple[Issue, int]] = []
    for item in tx_data.items:
        issue = session.get(Issue, item.issue_id)
        if not issue or not issue.esta_activo or issue.stock <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El cómic con ID {item.issue_id} no está disponible o no tiene stock.",
            )
        if item.cantidad > issue.stock:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock insuficiente para '{issue.titulo}'. Solicitado: {item.cantidad}, disponible: {issue.stock}.",
            )
        items_validados.append((issue, item.cantidad))

    new_buy = Buys(customer_id=tx_data.customer_id, total=0.0)
    session.add(new_buy)
    session.flush()

    calculated_total = 0.0

    for issue, cantidad in items_validados:
        issue.stock -= cantidad
        if issue.stock <= 0:
            issue.stock = 0
            issue.esta_activo = False  # Inactivación automática al agotar stock

        calculated_total += issue.precio * cantidad
        session.add(issue)

        existing_link = session.get(BuysIssueLink, (new_buy.id, issue.id))
        if existing_link:
            existing_link.cantidad += cantidad
            session.add(existing_link)
        else:
            link = BuysIssueLink(
                buys_id=new_buy.id,
                issue_id=issue.id,
                cantidad=cantidad,
            )
            session.add(link)

    new_buy.total = calculated_total
    session.add(new_buy)
    session.commit()
    session.refresh(new_buy)

    links = session.exec(
        select(BuysIssueLink).where(BuysIssueLink.buys_id == new_buy.id)
    ).all()
    processed_items = [
        BuyItem(issue_id=link.issue_id, cantidad=link.cantidad) for link in links
    ]

    return Buy(
        id=new_buy.id,
        customer_id=new_buy.customer_id,
        fecha=new_buy.fecha,
        total=new_buy.total,
        items=processed_items,
    )


# CREATE (Formulario HTML)
@router.post("/form")
def create_buy_from_form(
    request: Request,
    session: SessionDep,
    customer_id: int = Form(...),
    issue_id: int = Form(...),
    cantidad: int = Form(..., ge=1),
):
    customer = session.get(Customer, customer_id)
    issue = session.get(Issue, issue_id)

    error_msg = None
    if not customer:
        error_msg = "El cliente seleccionado no existe."
    elif not issue or not issue.esta_activo or issue.stock <= 0:
        error_msg = "El cómic seleccionado no está disponible o está agotado."
    elif cantidad > issue.stock:
        error_msg = (
            f"No se puede realizar la compra: solicitaste {cantidad} unidades de "
            f"'{issue.titulo}', pero solo hay {issue.stock} disponibles en inventario."
        )

    if error_msg:
        customers = session.exec(select(Customer)).all()
        issues = session.exec(
            select(Issue).where(Issue.esta_activo == True, Issue.stock > 0)
        ).all()
        return templates.TemplateResponse(
            request=request,
            name="buys.html",
            context={
                "buys": _build_buys_view_data(session),
                "customers": customers,
                "issues": issues,
                "error": error_msg,
            },
            status_code=400,
        )

    issue.stock -= cantidad
    if issue.stock <= 0:
        issue.stock = 0
        issue.esta_activo = False  # Inactivación automática al llegar a 0

    total_compra = issue.precio * cantidad

    new_buy = Buys(customer_id=customer.id, total=total_compra)
    session.add(new_buy)
    session.flush()

    link = BuysIssueLink(buys_id=new_buy.id, issue_id=issue.id, cantidad=cantidad)
    session.add(issue)
    session.add(link)
    session.commit()
    return RedirectResponse(url="/buys/", status_code=303)


# UPDATE (Formulario HTML - Reasignar cliente de la venta)
@router.post("/edit/{buy_id}")
def update_buy_from_form(
    buy_id: int,
    session: SessionDep,
    customer_id: int = Form(...),
):
    buy_db = session.get(Buys, buy_id)
    customer = session.get(Customer, customer_id)
    if not buy_db or not customer:
        raise HTTPException(status_code=404, detail="Compra o cliente no encontrado")

    buy_db.customer_id = customer.id
    session.add(buy_db)
    session.commit()
    return RedirectResponse(url="/buys/", status_code=303)


# KILL (Formulario HTML - Anula la compra, restaura stock y reactiva si estaba en 0)
@router.post("/delete/{buy_id}")
def delete_buy_from_form(buy_id: int, session: SessionDep):
    buy_db = session.get(Buys, buy_id)
    if not buy_db:
        raise HTTPException(status_code=404, detail="Compra no encontrada")

    links = session.exec(
        select(BuysIssueLink).where(BuysIssueLink.buys_id == buy_id)
    ).all()
    for link in links:
        issue = session.get(Issue, link.issue_id)
        if issue:
            issue.stock += link.cantidad
            if issue.stock > 0:
                issue.esta_activo = True
            session.add(issue)
        session.delete(link)

    session.delete(buy_db)
    session.commit()
    return RedirectResponse(url="/buys/", status_code=303)


# FIND - ALL (Negociación de contenido HTML / JSON)
@router.get("/")
def get_all_buys(request: Request, session: SessionDep):
    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        customers = session.exec(select(Customer)).all()
        issues = session.exec(
            select(Issue).where(Issue.esta_activo == True, Issue.stock > 0)
        ).all()
        return templates.TemplateResponse(
            request=request,
            name="buys.html",
            context={
                "buys": _build_buys_view_data(session),
                "customers": customers,
                "issues": issues,
                "error": None,
            },
        )

    buys_list = session.exec(select(Buys)).all()
    result: list[Buy] = []

    for buy in buys_list:
        links = session.exec(
            select(BuysIssueLink).where(BuysIssueLink.buys_id == buy.id)
        ).all()
        items = [BuyItem(issue_id=link.issue_id, cantidad=link.cantidad) for link in links]
        result.append(
            Buy(
                id=buy.id,
                customer_id=buy.customer_id,
                fecha=buy.fecha,
                total=buy.total,
                items=items,
            )
        )

    return result


# FIND - ONE
@router.get("/{buy_id}", response_model=Buy)
def get_one_buy(buy_id: int, session: SessionDep):
    statement = select(Buys).where(Buys.id == buy_id)
    buy = session.exec(statement).first()
    if not buy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Buy not found",
        )

    links = session.exec(
        select(BuysIssueLink).where(BuysIssueLink.buys_id == buy.id)
    ).all()
    items = [BuyItem(issue_id=link.issue_id, cantidad=link.cantidad) for link in links]

    return Buy(
        id=buy.id,
        customer_id=buy.customer_id,
        fecha=buy.fecha,
        total=buy.total,
        items=items,
    )


# KILL (API JSON)
@router.delete("/{buy_id}")
def delete_buy(buy_id: int, session: SessionDep):
    statement = select(Buys).where(Buys.id == buy_id)
    buy = session.exec(statement).first()
    if not buy:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Buy not found",
        )

    links = session.exec(
        select(BuysIssueLink).where(BuysIssueLink.buys_id == buy.id)
    ).all()
    for link in links:
        issue = session.get(Issue, link.issue_id)
        if issue:
            issue.stock += link.cantidad
            if issue.stock > 0:
                issue.esta_activo = True
            session.add(issue)
        session.delete(link)

    session.delete(buy)
    session.commit()
    return {"detail": "Buy cancelled and stock restored"}