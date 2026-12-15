"""Private master backup controls; recovery itself remains an offline CLI operation."""
import logging
import secrets
from datetime import datetime, timezone
from threading import Lock
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict
from backend.core.backup import backup_database
from backend.director.live import ROOT, HEADERS, local_only, master, reply

router=APIRouter()
PATH='/api/v1/director/recovery'
GATE=Lock()
logger=logging.getLogger('bebox')


class Confirm(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    confirmed:Literal[True]


@router.get('/studio/recovery',include_in_schema=False)
def page():
    return FileResponse(ROOT/'recovery.html',headers=HEADERS)


@router.get('/live/assets/recovery.js',include_in_schema=False)
def script():
    return FileResponse(ROOT/'recovery.js',headers=HEADERS)


@router.post(PATH+'/backup',status_code=201)
def backup(request:Request,body:Confirm):
    local_only(request)
    with request.app.state.engine.connect() as conn:
        master(conn,request)
    if not GATE.acquire(blocking=False):
        raise HTTPException(409,'Backup already in progress')
    try:
        source=request.app.state.settings.database
        folder=source.parent/'backups'
        name='bebox-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+secrets.token_hex(4)+'.sqlite3'
        backup_database(source,folder/name)
        return reply({'filename':name,'folder':str(folder),'private':True},201)
    except (OSError, ValueError, TimeoutError) as exc:
        logger.warning('Local backup failed: %s',type(exc).__name__)
        raise HTTPException(503,'Backup failed; source left unchanged') from None
    except Exception as exc:
        # SQLite errors may include filesystem details; do not leak them.
        logger.warning('Local backup failed: %s',type(exc).__name__)
        raise HTTPException(503,'Backup failed; source left unchanged') from None
    finally:
        GATE.release()
