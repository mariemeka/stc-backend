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
# Données STC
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

# Liste ordonnée des sous-titres reçus
merged_subtitles = []

# -----------------------
# WebSocket
# -----------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    global fragment_index

    await websocket.accept()
    name = None
    current_fragment = None

    try:
        while True:
            data = await websocket.receive_json()

            # Connexion
            if data["type"] == "join":
                name = data["name"]
                connected_subtitlers[name] = websocket
                print(f"[WS] {name} connecté")

                # Attribution du fragment
                current_fragment = fragments[fragment_index % len(fragments)]
                fragment_index += 1

                await websocket.send_json({
                    "type": "fragment",
                    "content": current_fragment
                })

            # Réception sous-titre
            elif data["type"] == "subtitle":
                subtitle_text = data["content"]

                merged_subtitles.append(subtitle_text)

                print(f"[FUSION] {name} → '{subtitle_text}'")

                # Sous-titre fusionné
                final_text = " ".join(merged_subtitles)

                # Diffusion à tous
                for ws in connected_subtitlers.values():
                    await ws.send_json({
                        "type": "final",
                        "content": final_text
                    })

    except WebSocketDisconnect:
        if name:
            connected_subtitlers.pop(name, None)
            print(f"[WS] {name} déconnecté")
