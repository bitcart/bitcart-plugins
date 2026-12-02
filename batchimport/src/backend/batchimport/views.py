import codecs
import importlib
import importlib.util
import traceback
from typing import Any

from aiocsv import AsyncDictReader
from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.security import SecurityScopes
from pydantic import ValidationError

from api import models, utils
from api.constants import AuthScopes
from api.plugins import DIRoute, DIScope, FromDI, get_plugin_logger
from api.types import AuthServiceProtocol

router = APIRouter(route_class=DIRoute)

logger = get_plugin_logger(__name__)


class AsyncTextReaderWrapper:
    def __init__(self, obj: Any, encoding: str, errors: str = "strict") -> None:
        self.obj = obj

        decoder_factory = codecs.getincrementaldecoder(encoding)
        self.decoder = decoder_factory(errors)

    async def read(self, size: int) -> str:
        raw_data = await self.obj.read(size)

        if not raw_data:
            return self.decoder.decode(b"", final=True)

        return self.decoder.decode(raw_data, final=False)


def find_class(module_name: str, class_name: str) -> Any:
    if importlib.util.find_spec(module_name) is None:
        return None
    return getattr(importlib.import_module(module_name), class_name, None)


def format_error_without_values(exc: Exception) -> str:
    description = type(exc).__name__
    if isinstance(exc, ValidationError):
        for error in exc.errors(include_url=False, include_context=False, include_input=False):
            description += f"\n{'.'.join(map(str, error['loc']))}: {error['type']}"
    return f"{description}\n{''.join(traceback.format_tb(exc.__traceback__))}"


@router.post("/{table}")
async def batchimport(
    auth_service: FromDI[AuthServiceProtocol],
    request: Request,
    table: str,
    file: UploadFile = File(...),
) -> Any:
    singular = table[:-1] if len(table) > 1 and table.endswith("s") else table
    model_name = singular.capitalize()
    plural_module = f"{singular}s"
    schema_cls = service_cls = None
    if model_name in models.all_tables:
        schema_cls = find_class(f"api.schemas.{plural_module}", f"Create{model_name}")
        service_cls = find_class(f"api.services.crud.{plural_module}", f"{model_name}Service")
    if schema_cls is None or service_cls is None:
        raise HTTPException(404, f"Table {table} not found")
    scope = f"{model_name.lower()}_management"
    if scope not in utils.authorization.get_all_scopes():
        scope = AuthScopes.FULL_CONTROL
    auth_token = await utils.authorization.auth_dependency.parse_token(request)
    user, _ = await auth_service.find_user_and_check_permissions(
        auth_token, SecurityScopes([AuthScopes.SERVER_MANAGEMENT, scope])
    )
    total = 0
    successful = 0
    async for row in AsyncDictReader(AsyncTextReaderWrapper(file, "utf-8-sig")):
        total += 1
        try:
            data = schema_cls(**row)
            async with request.app.state.dishka_container(scope=DIScope.REQUEST) as row_container:
                service = await row_container.get(service_cls)
                await service.create(data, user)
            successful += 1
        except Exception as e:
            logger.error(f"Error importing row {total} of {table}: {format_error_without_values(e)}")
    return {"total": total, "successful": successful}
