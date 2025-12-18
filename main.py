from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="STC - Sous-titrage Collaboratif")

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

# --- Gestion des sous-titreurs connectés ---
connected_subtitlers = {}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    name = None

    try:
        while True:
            data = await websocket.receive_json()

            # Enregistrement du sous-titreur
            if data["type"] == "join":
                name = data["name"]
                connected_subtitlers[name] = websocket
                print(f"[WS] {name} connecté")

                await websocket.send_json({
                    "type": "info",
                    "message": f"Bienvenue {name}, connexion réussie."
                })

    except WebSocketDisconnect:
        if name:
            connected_subtitlers.pop(name, None)
            print(f"[WS] {name} déconnecté")
