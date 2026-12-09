import json
import os
from typing import List

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Hafezi Ostad Backend", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def send_json(self, websocket: WebSocket, payload: dict) -> None:
        await websocket.send_text(json.dumps(payload, ensure_ascii=False))


manager = ConnectionManager()


@app.get("/")
async def root():
    return {
        "status": "ok",
        "service": "Hafezi Ostad Backend",
        "websocket_endpoint": "/ws/hafezi",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.websocket("/ws/hafezi")
async def hafezi_websocket(websocket: WebSocket):
    await manager.connect(websocket)
    await manager.send_json(
        websocket,
        {
            "type": "connected",
            "message": "হাফেজী ওস্তাদ সার্ভারের সাথে সংযুক্ত হয়েছে।",
        },
    )

    try:
        while True:
            message = await websocket.receive()

            if message.get("type") == "websocket.disconnect":
                break

            # টেক্সট বা JSON মেসেজ এলে
            if "text" in message and message["text"] is not None:
                raw_text = message["text"]
                try:
                    data = json.loads(raw_text)
                    msg_type = data.get("type", "text")

                    if msg_type == "ping":
                        await manager.send_json(websocket, {"type": "pong"})
                    else:
                        await manager.send_json(
                            websocket,
                            {
                                "type": "response",
                                "received_type": msg_type,
                                "data": data,
                                "reply": "মেসেজ গৃহীত হয়েছে।",
                            },
                        )
                except json.JSONDecodeError:
                    await manager.send_json(
                        websocket,
                        {
                            "type": "response",
                            "received_type": "plain_text",
                            "text": raw_text,
                            "reply": f"প্রাপ্ত বার্তা: {raw_text}",
                        },
                    )

            # বাইনারি অডিও বা ডেটা চাঙ্ক এলে
            elif "bytes" in message and message["bytes"] is not None:
                audio_bytes = message["bytes"]
                await manager.send_json(
                    websocket,
                    {
                        "type": "audio_ack",
                        "bytes_received": len(audio_bytes),
                        "reply": f"{len(audio_bytes)} বাইট অডিও ডেটা পাওয়া গেছে।",
                    },
                )

    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as exc:
        manager.disconnect(websocket)
        try:
            await manager.send_json(
                websocket,
                {
                    "type": "error",
                    "message": str(exc),
                },
            )
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)