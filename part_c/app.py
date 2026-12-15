"""Starlette web app for Daily Brew Part C ('Where is my order?' support tool)."""

from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

try:
    from .db import (
        BASE_DIR,
        DEFAULT_DATA_DIR,
        DEFAULT_DB_PATH,
        get_dashboard_stats,
        get_flagged_orders,
        get_open_tickets,
        init_db,
        search_customer_orders,
        send_ticket_reply,
    )
except ImportError:
    from db import (
        BASE_DIR,
        DEFAULT_DATA_DIR,
        DEFAULT_DB_PATH,
        get_dashboard_stats,
        get_flagged_orders,
        get_open_tickets,
        init_db,
        search_customer_orders,
        send_ticket_reply,
    )

STATIC_DIR = BASE_DIR / "static"


def create_app(db_path: Path = DEFAULT_DB_PATH, data_dir: Path = DEFAULT_DATA_DIR) -> Starlette:
    """Create a configured Starlette application (testable with custom DB paths)."""

    @asynccontextmanager
    async def lifespan(app: Starlette):
        init_db(db_path=db_path, data_dir=data_dir)
        yield

    async def index(request: Request):
        return FileResponse(STATIC_DIR / "index.html")

    async def api_stats(request: Request):
        return JSONResponse(get_dashboard_stats(db_path=db_path))

    async def api_search(request: Request):
        q = request.query_params.get("q", "")
        return JSONResponse(search_customer_orders(q, db_path=db_path))

    async def api_tickets(request: Request):
        return JSONResponse({"tickets": get_open_tickets(db_path=db_path)})

    async def api_flagged_orders(request: Request):
        return JSONResponse({"orders": get_flagged_orders(db_path=db_path)})

    async def api_reply(request: Request):
        ticket_id = request.path_params["ticket_id"]
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON body."}, status_code=400)

        reply_text = str(body.get("reply_text", ""))
        resolve = bool(body.get("resolve", True))
        try:
            result = send_ticket_reply(
                ticket_id=ticket_id,
                reply_text=reply_text,
                resolve=resolve,
                db_path=db_path,
            )
            return JSONResponse(result)
        except ValueError as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        except KeyError as exc:
            return JSONResponse({"error": str(exc)}, status_code=404)

    async def api_reload(request: Request):
        init_db(db_path=db_path, data_dir=data_dir, force_reload=True)
        return JSONResponse({"status": "reloaded", "stats": get_dashboard_stats(db_path=db_path)})

    routes = [
        Route("/", index, methods=["GET"]),
        Route("/api/stats", api_stats, methods=["GET"]),
        Route("/api/search", api_search, methods=["GET"]),
        Route("/api/tickets", api_tickets, methods=["GET"]),
        Route("/api/flagged-orders", api_flagged_orders, methods=["GET"]),
        Route("/api/tickets/{ticket_id}/reply", api_reply, methods=["POST"]),
        Route("/api/reload", api_reload, methods=["POST"]),
        Mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static"),
    ]

    return Starlette(routes=routes, lifespan=lifespan)


app = create_app()
