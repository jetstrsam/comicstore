import csv
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import select
from db import SessionDep, create_tables
import models
from models import Buys, Customer, Issue
from routers import buys_router, issues, users

app = FastAPI(
    title="Maverick Comic Collection V0.3",
    description="API y Aplicación Web para gestión de inventario y analítica de tienda de cómics",
    version="0.3.0",
    lifespan=create_tables,
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.include_router(users.router)
app.include_router(issues.router)
app.include_router(buys_router.router)


def cargar_dataset_externo() -> dict[str, dict]:
    ruta_csv = Path("data/market_benchmark.csv")
    benchmark = {}
    if not ruta_csv.exists():
        return benchmark
    with ruta_csv.open(mode="r", encoding="utf-8") as archivo:
        lector = csv.DictReader(archivo)
        for fila in lector:
            editorial = fila["editorial"].strip()
            benchmark[editorial.lower()] = {
                "editorial": editorial,
                "precio_mercado": float(fila["precio_mercado"]),
                "demanda_global": fila["demanda_global"].strip(),
                "rotacion_dias": int(fila["rotacion_dias"]),
            }
    return benchmark


@app.get("/")
def home(request: Request, session: SessionDep):
    issues_list = session.exec(select(Issue).where(Issue.esta_activo == True)).all()
    customers_list = session.exec(select(Customer)).all()
    buys_list = session.exec(select(Buys)).all()

    total_ingresos = sum(b.total for b in buys_list)
    total_stock = sum(i.stock for i in issues_list)

    # Datos agregados para gráficas en Chart.js
    titulos_comics = [f"{i.titulo} #{i.numero}" for i in issues_list]
    stock_comics = [i.stock for i in issues_list]
    precios_comics = [i.precio for i in issues_list]

    # Distribución de stock por editorial
    stock_por_editorial: dict[str, int] = {}
    for comic in issues_list:
        stock_por_editorial[comic.editorial] = (
            stock_por_editorial.get(comic.editorial, 0) + comic.stock
        )

    payload = {
        "total_issues": len(issues_list),
        "total_customers": len(customers_list),
        "total_buys": len(buys_list),
        "total_ingresos": round(total_ingresos, 2),
        "total_stock": total_stock,
        "titulos_comics": titulos_comics,
        "stock_comics": stock_comics,
        "precios_comics": precios_comics,
        "editoriales_labels": list(stock_por_editorial.keys()),
        "editoriales_stock": list(stock_por_editorial.values()),
    }

    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context=payload,
        )
    return payload


@app.get("/analytics")
def analytics_report(request: Request, session: SessionDep):
    issues_list = session.exec(select(Issue).where(Issue.esta_activo == True)).all()
    benchmark = cargar_dataset_externo()

    # Agrupar precios y stock reales de la tienda por editorial
    resumen_tienda: dict[str, dict] = {}
    for comic in issues_list:
        clave = comic.editorial.strip().lower()
        if clave not in resumen_tienda:
            resumen_tienda[clave] = {
                "editorial": comic.editorial.strip(),
                "precios": [],
                "stock": 0,
                "cantidad_titulos": 0,
            }
        resumen_tienda[clave]["precios"].append(comic.precio)
        resumen_tienda[clave]["stock"] += comic.stock
        resumen_tienda[clave]["cantidad_titulos"] += 1

    comparativa = []
    hallazgos = []

    for clave, datos in resumen_tienda.items():
        precio_tienda = round(sum(datos["precios"]) / len(datos["precios"]), 2)
        ref = benchmark.get(clave)
        if ref:
            diferencia = round(precio_tienda - ref["precio_mercado"], 2)
            estado = (
                "Más económico que el mercado"
                if diferencia < 0
                else ("En línea con el mercado" if diferencia == 0 else "Por encima del mercado")
            )
            comparativa.append(
                {
                    "editorial": datos["editorial"],
                    "titulos": datos["cantidad_titulos"],
                    "stock": datos["stock"],
                    "precio_tienda": precio_tienda,
                    "precio_mercado": ref["precio_mercado"],
                    "diferencia": diferencia,
                    "demanda_global": ref["demanda_global"],
                    "estado": estado,
                }
            )
            if diferencia < 0 and ref["demanda_global"] == "Alta":
                hallazgos.append(
                    f"{datos['editorial']} tiene alta demanda externa y precio competitivo (${precio_tienda} vs ${ref['precio_mercado']} mercado): oportunidad de margen."
                )
            elif diferencia > 0 and datos["stock"] > 5:
                hallazgos.append(
                    f"{datos['editorial']} supera el precio promedio del mercado por ${diferencia} con {datos['stock']} unidades en inventario: considerar promoción."
                )
        else:
            comparativa.append(
                {
                    "editorial": datos["editorial"],
                    "titulos": datos["cantidad_titulos"],
                    "stock": datos["stock"],
                    "precio_tienda": precio_tienda,
                    "precio_mercado": None,
                    "diferencia": None,
                    "demanda_global": "Sin referencia",
                    "estado": "Editorial de nicho / local",
                }
            )

    if not hallazgos:
        hallazgos.append(
            "Registra cómics de editoriales como Marvel, DC Comics o Image para generar alertas automáticas frente al benchmark externo."
        )

    payload = {
        "comparativa": comparativa,
        "hallazgos": hallazgos,
        "chart_editoriales": [c["editorial"] for c in comparativa if c["precio_mercado"] is not None],
        "chart_precio_tienda": [c["precio_tienda"] for c in comparativa if c["precio_mercado"] is not None],
        "chart_precio_mercado": [c["precio_mercado"] for c in comparativa if c["precio_mercado"] is not None],
    }

    accept = request.headers.get("accept", "")
    if "text/html" in accept:
        return templates.TemplateResponse(
            request=request,
            name="analytics.html",
            context=payload,
        )
    return payload