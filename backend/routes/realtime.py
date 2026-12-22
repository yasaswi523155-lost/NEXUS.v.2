import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect


router = APIRouter(tags=["realtime"])


@router.websocket("/ws/status")
async def status_socket(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            await asyncio.sleep(1.0)
            await websocket.send_json(websocket.app.state.runtime.snapshot())
    except WebSocketDisconnect:
        return
