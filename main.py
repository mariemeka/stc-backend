from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import time
import re

# -----------------------
# App FastAPI
# -----------------------

app = FastAPI(title="STC - Sous-titrage Collaboratif")
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
def home():
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/metrics", response_class=HTMLResponse)
def metrics_page():
    with open("static/metrics.html", "r", encoding="utf-8") as f:
        return f.read()


# -----------------------
# Données globales
# -----------------------

connected_subtitlers = {}
subtitlers_stats = {}

# -----------------------
# Fragmentation temporelle
# -----------------------

SEGMENT_DURATION = 6
TOTAL_DURATION = 60

fragments_pool = []

def init_fragments():
    fragments_pool.clear()
    t = 0.0
    fid = 0
    while t < TOTAL_DURATION:
        fragments_pool.append({
             "id": fid,
             "start": t,
             "end": t + SEGMENT_DURATION,
             "submissions": [],
             "submitted_by": set()
        })
        fid += 1
        t += SEGMENT_DURATION

init_fragments()

# -----------------------
# Correction simple
# -----------------------

def simple_correction(text: str) -> str:
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+'\s*", "'", text)

    if text:
        text = text[0].upper() + text[1:]

    if text and text[-1] not in ".!?":
        text += "."

    return text

# -----------------------
# WebSocket
# -----------------------

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    name = None

    try:
        while True:
            data = await websocket.receive_json()
            # Client métriques (lecture seule)
            if data["type"] == "metrics_client":
                await websocket.send_json({
                    "type": "metrics",
                    "stats": subtitlers_stats
                })
                continue


            # -----------------------
            # Connexion
            # -----------------------
            if data["type"] == "join":
                name = data["name"]
                connected_subtitlers[name] = websocket

                subtitlers_stats[name] = {
                    "fragments": 0,
                    "words": 0,
                    "total_time": 0.0,
                    "fragment_start": 0.0
                }

                print(f"[WS] {name} connecté")

                await websocket.send_json({
                    "type": "fragments_list",
                    "fragments": [
                        {
                            "id": f["id"],
                            "start": f["start"],
                            "end": f["end"]
                        }
                        for f in fragments_pool
                    ]
                })

            # -----------------------
            # Acceptation fragment
            # -----------------------
            elif data["type"] == "accept_fragment":
                frag_id = data["fragment_id"]
                fragment = next((f for f in fragments_pool if f["id"] == frag_id), None)
                if not fragment:
                    continue
              

                subtitlers_stats[name]["fragment_start"] = time.time()

                await websocket.send_json({
                    "type": "fragment",
                    "fragment_id": frag_id,
                    "start": fragment["start"],
                    "end": fragment["end"]
                })

            # -----------------------
            # Soumission fragment
            # -----------------------
            elif data["type"] == "submit_fragment":
                if subtitlers_stats[name]["fragment_start"] == 0.0:
                    print(f"[REFUS] {name} tente de soumettre sans fragment accepté")
                    continue

                frag_id = data["fragment_id"]
                text = data["content"]

                fragment = next((f for f in fragments_pool if f["id"] == frag_id), None)
                if not fragment:
                    continue

                #  Déjà soumis par cet utilisateur
                if name in fragment["submitted_by"]:
                    print(f"[REFUS] {name} a déjà soumis le fragment {frag_id}")
                    continue

                fragment["submitted_by"].add(name)

                end_time = time.time()
                start_time = subtitlers_stats[name]["fragment_start"]
                duration = end_time - start_time

                word_count = len(text.split())

                subtitlers_stats[name]["fragments"] += 1
                subtitlers_stats[name]["words"] += word_count
                subtitlers_stats[name]["total_time"] += duration

                fragment["submissions"].append({
                    "user": name,
                    "text": simple_correction(text),
                    "time": duration,
                    "words": word_count
                })

                print(f"[SUBMIT] {name} → fragment {frag_id} ({word_count} mots, {duration:.2f}s)")
                # Diffuser les métriques à tous les clients métriques + sous-titreurs
                for ws in connected_subtitlers.values():
                    await ws.send_json({
                        "type": "metrics",
                        "stats": subtitlers_stats
                    })


    except WebSocketDisconnect:
        if name:
            connected_subtitlers.pop(name, None)
            subtitlers_stats.pop(name, None)
            print(f"[WS] {name} déconnecté")
