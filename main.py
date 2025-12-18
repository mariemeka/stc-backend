from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import re
import time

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
# Données STC
# -----------------------

connected_subtitlers = {}      # name -> websocket
subtitlers_stats = {}          # name -> metrics

fragments = [
    "Bonjour à tous",
    "Aujourd’hui nous allons parler",
    "du sous-titrage collaboratif",
    "en temps réel",
    "et de ses avantages"
]

fragment_index = 0
merged_subtitles = []

# -----------------------
# Correction simple
# -----------------------

def simple_correction(text: str) -> str:
    text = text.strip()

    # Nettoyage des espaces multiples
    text = re.sub(r"\s+", " ", text)

    # Corriger les espaces avant/après apostrophe
    text = re.sub(r"\s+'\s*", "'", text)

    # Majuscule au début
    if text:
        text = text[0].upper() + text[1:]

    # Ajouter un point si absent
    if text and text[-1] not in ".!?":
        text += "."

    return text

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
            # Client métriques (lecture seule)
            if data["type"] == "metrics_client":
                print("[WS] Client métriques connecté")

                # Envoi immédiat de l'état actuel
                await websocket.send_json({
                    "type": "metrics",
                    "stats": subtitlers_stats
                })
                continue


            # -----------------------
            # Connexion sous-titreur
            # -----------------------
            if data["type"] == "join":
                name = data["name"]
                connected_subtitlers[name] = websocket

                # Initialisation des métriques
                subtitlers_stats[name] = {
                    "fragments": 0,
                    "words": 0,
                    "total_time": 0.0,
                    "fragment_start": time.time()
                }

                print(f"[WS] {name} connecté")

                # Attribution du fragment (round-robin simple)
                current_fragment = fragments[fragment_index % len(fragments)]
                fragment_index += 1

                subtitlers_stats[name]["fragment_start"] = time.time()

                await websocket.send_json({
                    "type": "fragment",
                    "content": current_fragment
                })

            # -----------------------
            # Réception sous-titre
            # -----------------------
            elif data["type"] == "subtitle" and name is not None:
                subtitle_text = data["content"]

                # --- métriques ---
                end_time = time.time()
                start_time = subtitlers_stats[name]["fragment_start"]
                duration = end_time - start_time

                word_count = len(subtitle_text.split())

                subtitlers_stats[name]["fragments"] += 1
                subtitlers_stats[name]["words"] += word_count
                subtitlers_stats[name]["total_time"] += duration

                # Correction + fusion
                corrected = simple_correction(subtitle_text)
                merged_subtitles.append(corrected)

                print(f"[CORRECTION] {name} → '{corrected}'")

                final_text = " ".join(merged_subtitles)

                # Calcul vitesse
                speed = (
                    subtitlers_stats[name]["words"] /
                    subtitlers_stats[name]["total_time"]
                    if subtitlers_stats[name]["total_time"] > 0 else 0
                )

                print(
                    f"[METRICS] {name} | "
                    f"fragments={subtitlers_stats[name]['fragments']} | "
                    f"words={subtitlers_stats[name]['words']} | "
                    f"time={subtitlers_stats[name]['total_time']:.2f}s | "
                    f"speed={speed:.2f} w/s"
                )
                subtitlers_stats[name]["fragment_start"] = time.time()
                
                # Diffusion des métriques
                for ws in connected_subtitlers.values():
                    await ws.send_json({
                        "type": "metrics",
                        "stats": subtitlers_stats
                    })


                # Diffusion du sous-titre final à tous
                for ws in connected_subtitlers.values():
                    await ws.send_json({
                        "type": "final",
                        "content": final_text
                    })

    except WebSocketDisconnect:
        if name:
            connected_subtitlers.pop(name, None)
            subtitlers_stats.pop(name, None)
            print(f"[WS] {name} déconnecté")
