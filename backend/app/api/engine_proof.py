"""The engine proves to the desktop app that it is the engine of this installation (core/app_auth.py)."""
import asyncio
from concurrent.futures import ThreadPoolExecutor

from fastapi import APIRouter, Request

from app.core import app_auth

router = APIRouter()
_lookup = ThreadPoolExecutor(1, thread_name_prefix="proof")   # not one of the worker threads: they can all be busy


@router.post("/proof")
async def proof(body: app_auth.Challenge, request: Request):
    # async on purpose: answers also while every worker thread is busy. In Docker a name is looked up now and then, off
    # the loop.
    if app_auth._published_ports() and not app_auth.addresses_known():
        return await asyncio.get_running_loop().run_in_executor(_lookup, app_auth.prove, request, body.challenge)
    return app_auth.prove(request, body.challenge)
