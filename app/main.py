import os
import re
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .copilot import answer
from .db import Database
from .models import (
    Analytics,
    ClusterId,
    Answer,
    Decision,
    DecisionInput,
    GrievancePage,
    Intervention,
    InterventionInput,
    InterventionUpdate,
    Question,
    Service,
)
from .security import ApiGuard
from .workflow import Workflow, WorkflowError

COOKIE = "nivaaran_workspace"
DIST = Path(__file__).resolve().parents[1] / "web" / "dist"


def create_app(database=None):
    db = database or Database()
    workflow = Workflow(db)

    @asynccontextmanager
    async def lifespan(_app):
        db.initialize()
        workflow.invalidate()
        yield

    app = FastAPI(
        title="NIVAARAN AI",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(ApiGuard, limit=int(os.getenv("NIVAARAN_RATE_LIMIT", "120")))
    origins = [
        item.strip()
        for item in os.getenv("NIVAARAN_CORS", "").split(",")
        if item.strip()
    ]
    if "*" in origins:
        raise ValueError("NIVAARAN_CORS must use explicit origins")
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH"],
            allow_headers=["Content-Type", "X-Nivaaran-Request"],
        )

    def scope(request: Request, response: Response):
        token = request.cookies.get(COOKIE, "")
        if not re.fullmatch(r"[a-f0-9]{48}", token):
            token = secrets.token_hex(24)
            response.set_cookie(
                COOKIE,
                token,
                httponly=True,
                samesite="strict",
                secure=os.getenv("NIVAARAN_SECURE_COOKIE") == "1",
                max_age=604800,
            )
        return token

    @app.exception_handler(WorkflowError)
    async def business_error(_request, exc):
        return JSONResponse({"error": exc.message}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, exc):
        errors = [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            {"error": "Check the submitted fields", "fields": errors}, status_code=422
        )

    @app.exception_handler(500)
    async def server_error(_request, _exc):
        return JSONResponse(
            {"error": "The service could not complete this request"}, status_code=500
        )

    api = APIRouter(prefix="/api")

    @api.get("/health")
    def health():
        with db.connect() as conn:
            conn.execute("SELECT 1 FROM complaints LIMIT 1").fetchone()
        return {"status": "ok", "dataset": "synthetic"}

    @api.get("/analytics", response_model=Analytics)
    def analytics(request: Request, response: Response):
        scope(request, response)
        return workflow.analytics()[1]

    @api.get("/grievances", response_model=GrievancePage)
    def grievances(
        q: Annotated[str, Query(max_length=120)] = "",
        district: Annotated[str, Query(max_length=60)] = "",
        service: Service | None = None,
        status: Literal["Open", "Resolved"] | None = None,
        page: Annotated[int, Query(ge=1, le=10_000)] = 1,
        size: Annotated[int, Query(ge=1, le=100)] = 15,
    ):
        return db.grievances(
            {"q": q, "district": district, "service": service, "status": status},
            page,
            size,
        )

    @api.get("/decisions", response_model=list[Decision])
    def decisions(request: Request, response: Response):
        return workflow.decisions(scope(request, response))

    @api.put("/clusters/{cluster}/hypotheses/{hypothesis}", response_model=Decision)
    def decide(
        cluster: ClusterId,
        hypothesis: Literal["shared", "local"],
        form: DecisionInput,
        request: Request,
        response: Response,
    ):
        return workflow.decide(scope(request, response), cluster, hypothesis, form)

    @api.get("/interventions", response_model=list[Intervention])
    def interventions(request: Request, response: Response):
        return workflow.interventions(scope(request, response))

    @api.post("/interventions", status_code=201, response_model=Intervention)
    def create(form: InterventionInput, request: Request, response: Response):
        return workflow.create(scope(request, response), form)

    @api.patch("/interventions/{item_id}", response_model=Intervention)
    def update(
        item_id: int, form: InterventionUpdate, request: Request, response: Response
    ):
        return workflow.update(scope(request, response), item_id, form)

    @api.post("/copilot", response_model=Answer)
    def copilot(form: Question, request: Request, response: Response):
        analytics = workflow.analytics()[1]
        interventions = workflow.intervention_records(scope(request, response))
        for index, item in enumerate(interventions):
            service, district = workflow.scope_for_cluster(item["cluster"], analytics)
            interventions[index] = {**item, "service": service, "district": district}
        summary, evidence = answer(form.question, analytics, interventions)
        return {"summary": summary, "evidence": evidence}

    app.include_router(api)
    if DIST.exists():
        app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(DIST / "index.html")

    return app


app = create_app()
