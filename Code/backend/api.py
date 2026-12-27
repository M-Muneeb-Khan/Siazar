"""Local FastAPI API for importing, reviewing, and exporting reconciliation runs."""

from collections import deque
from contextlib import asynccontextmanager
import os
from pathlib import Path
import re
from typing import Annotated, Literal

from fastapi import FastAPI, File, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from .csv_export import exceptions_csv, inventory_csv
from .csv_import import MAX_BYTES, CsvImportError, MappingError, parse_csv
from .reconciliation import Classification
from .storage import KINDS, BaseRunStore, RunError, RunStore

CODE_DIR = Path(__file__).resolve().parents[1]
PREFIX = "/api/v1"
UploadKind = Literal["inventory", "supplier"]
Revision = Annotated[int, Field(ge=0, strict=True)]
Page = Annotated[int, Query(ge=1, le=1_000_000)]
PageSize = Annotated[int, Query(ge=1, le=100)]


class NewRun(BaseModel):
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    sample: bool = False


class RevisionBody(BaseModel):
    revision: Revision


class Mappings(RevisionBody):
    inventory: dict[str, str]
    supplier: dict[str, str]


class ItemDecision(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)
    decision: Literal["approve", "skip"]


class Decisions(RevisionBody):
    decisions: list[ItemDecision] = Field(min_length=1, max_length=5_000)


class UploadLimit:
    """Bound the multipart envelope before handing it to the form parser."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "PUT"
            or not re.fullmatch(r"/api/v1/runs/[^/]+/files/[^/]+/?", scope["path"])
        ):
            await self.app(scope, receive, send)
            return

        queued = deque()
        size = 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            size += len(message.get("body", b""))
            if size > MAX_BYTES + 65_536:
                await JSONResponse({"message": "Multipart upload is too large."}, 413)(
                    scope, receive, send
                )
                return
            queued.append(message)
            if not message.get("more_body", False):
                break

        async def replay():
            if queued:
                return queued.popleft()
            return await receive()

        await self.app(scope, replay, send)


def create_app(database_path: Path | None = None, *, store: BaseRunStore | None = None) -> FastAPI:
    if store is None:
        database_url = os.environ.get("SIAZAR_DATABASE_URL") if database_path is None else None
        if database_url:
            from .postgres_storage import PostgresRunStore

            store = PostgresRunStore(database_url)
        else:
            path = database_path or Path(os.environ.get("SIAZAR_DB", CODE_DIR / "siazar.sqlite3"))
            store = RunStore(path)

    @asynccontextmanager
    async def lifespan(_app):
        store.initialize()
        yield

    api = FastAPI(title="Siazar API", lifespan=lifespan)
    api.add_middleware(UploadLimit)
    api.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition"],
    )

    @api.exception_handler(RunError)
    async def run_error(_request: Request, exc: RunError):
        return JSONResponse({"message": str(exc)}, exc.status)

    @api.exception_handler(MappingError)
    async def mapping_error(_request: Request, exc: MappingError):
        return JSONResponse({"message": str(exc)}, 422)

    @api.exception_handler(CsvImportError)
    async def csv_error(_request: Request, exc: CsvImportError):
        return JSONResponse({"message": str(exc)}, 400)

    @api.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        return JSONResponse({"message": str(exc.detail)}, exc.status_code, headers=exc.headers)

    @api.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        details = [{"field": list(error["loc"]), "message": error["msg"]} for error in exc.errors()]
        return JSONResponse({"message": "Invalid request.", "details": details}, 422)

    @api.post(PREFIX + "/runs", status_code=201)
    def create_run(body: NewRun = NewRun()):
        sample = {}
        if body.sample:
            for kind in KINDS:
                file = CODE_DIR / "fixtures" / f"{kind}.csv"
                sample[kind] = file.name, parse_csv(file.read_bytes())
        return store.create(body.currency, sample)

    @api.get(PREFIX + "/runs")
    def list_runs(page: Page = 1, page_size: PageSize = 25):
        return store.list_runs(page, page_size)

    @api.get(PREFIX + "/runs/{run_id}")
    def get_run(run_id: str, include_previews: bool = False):
        return store.get(run_id, previews=include_previews)

    @api.delete(PREFIX + "/runs/{run_id}", status_code=204)
    def delete_run(run_id: str):
        store.delete(run_id)
        return Response(status_code=204)

    @api.put(PREFIX + "/runs/{run_id}/files/{kind}")
    def upload_file(
        run_id: str,
        kind: UploadKind,
        file: Annotated[UploadFile, File()],
        revision: Annotated[int | None, Query(ge=0)] = None,
    ):
        contents = file.file.read(MAX_BYTES + 1)
        if len(contents) > MAX_BYTES:
            raise RunError(413, "CSV exceeds the 5 MiB limit.")
        name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
        name = "".join(char for char in name if char.isprintable()).strip()
        return store.upload(run_id, kind, name[:255] or f"{kind}.csv", parse_csv(contents), revision)

    @api.put(PREFIX + "/runs/{run_id}/mapping")
    def set_mapping(run_id: str, body: Mappings):
        return store.set_mapping(
            run_id, body.revision, {"inventory": body.inventory, "supplier": body.supplier}
        )

    @api.post(PREFIX + "/runs/{run_id}/compare")
    def compare_run(run_id: str, body: RevisionBody):
        return store.compare_run(run_id, body.revision)

    @api.get(PREFIX + "/runs/{run_id}/items")
    def list_items(
        run_id: str,
        classification: Classification | None = None,
        search: Annotated[str, Query(max_length=255)] = "",
        page: Page = 1,
        page_size: PageSize = 50,
    ):
        return store.items(run_id, classification, search, page, page_size)

    @api.put(PREFIX + "/runs/{run_id}/decisions")
    def save_decisions(run_id: str, body: Decisions):
        decisions = {item.item_id: item.decision for item in body.decisions}
        if len(decisions) != len(body.decisions):
            raise RunError(400, "Submit at most one decision per item.")
        return store.decide(run_id, body.revision, decisions)

    @api.post(PREFIX + "/runs/{run_id}/finalize")
    def finalize(run_id: str, body: RevisionBody):
        return store.finalize(run_id, body.revision)

    @api.get(PREFIX + "/runs/{run_id}/export/{kind}")
    def export(run_id: str, kind: Literal["inventory", "exceptions"]):
        table, mapping, items = store.export_snapshot(run_id)
        content = inventory_csv(table, mapping, items) if kind == "inventory" else exceptions_csv(items)
        return Response(
            content,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{kind}.csv"'},
        )

    return api


app = create_app()
