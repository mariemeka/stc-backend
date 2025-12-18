from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="STC - Sous-titrage Collaboratif")

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

# -----------------------
# Données STC (simples)
# -----------------------

connected_subtitlers = {}

fragments = [
    "Bonjour à tous",
    "Aujourd’hui nous allons parler",
    "du sous-titrage collaboratif",
    "en temps réel",
    "et de ses avantages"
]

fragment_index = 0

# -----------------------
# WebSocket
# -----------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    global fragment_index

    await websocket.accept()
    name = None

    try:
        while True:
            data = await websocket.receive_json()

            if data["type"] == "join":
                name = data["name"]
                connected_subtitlers[name] = websocket
                print(f"[WS] {name} connecté")

                # Attribution du fragment
                fragment = fragments[fragment_index % len(fragments)]
                fragment_index += 1

                await websocket.send_json({
                    "type": "fragment",
                    "content": fragment
                })

    except WebSocketDisconnect:
        if name:
            connected_subtitlers.pop(name, None)
            print(f"[WS] {name} déconnecté")
