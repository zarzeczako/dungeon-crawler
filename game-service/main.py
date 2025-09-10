import os
import uuid
import random
import requests
from typing import Optional
from fastapi import FastAPI, HTTPException, Body
from pydantic import BaseModel

app = FastAPI(title="Dungeon Crawler - Game Service")

ENEMY_SERVICE_URL = os.getenv("ENEMY_SERVICE_URL", "http://127.0.0.1:8001")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://127.0.0.1:8002")

SESSIONS = {}

# --- MODELS ---
class StartIn(BaseModel):
    player: Optional[str] = "Anon"

class StartOut(BaseModel):
    session_id: str
    message: str
    room: dict

class ActionIn(BaseModel):
    session_id: str
    action: str  # "attack" | "run"

class ActionOut(BaseModel):
    status: str  # "ongoing" | "cleared" | "dead"
    message: str
    player_hp: int
    enemy: Optional[dict] = None
    room_cleared: Optional[bool] = False

class UseItemIn(BaseModel):
    session_id: str
    item: str

# --- HELPERS ---
def fetch_enemy_from_service():
    r = requests.get(f"{ENEMY_SERVICE_URL}/enemy", timeout=2)
    r.raise_for_status()
    return r.json()

def roll_player_damage(player_atk, enemy_def):
    base = player_atk - enemy_def
    variance = random.randint(-1, 2)
    return max(1, base + variance)

def roll_enemy_damage(enemy_atk, player_def):
    base = enemy_atk - player_def
    variance = random.randint(-1, 1)
    return max(1, base + variance)

def init_inventory(session_id: str):
    try:
        requests.post(f"{INVENTORY_SERVICE_URL}/create_session", json={"session_id": session_id}).raise_for_status()
    except Exception as e:
        print("Warning: inventory-service not reachable:", e)

# --- ENDPOINTS ---
@app.post("/start", response_model=StartOut)
def start_game(payload: StartIn):
    session_id = str(uuid.uuid4())
    player = {
        "name": payload.player,
        "hp": 100,
        "max_hp": 100,
        "attack": 10,
        "defense": 2,
        "position": 0,
        "rooms_cleared": 0,
        "inventory": [],
    }

    enemy = fetch_enemy_from_service()
    room = {"type": "enemy", "enemy": enemy, "description": f"You see a {enemy['name']}."}
    SESSIONS[session_id] = {"player": player, "current_room": room, "status": "ongoing"}

    init_inventory(session_id)

    return {"session_id": session_id, "message": f"Welcome, {player['name']}!", "room": room}

@app.post("/action", response_model=ActionOut)
def do_action(payload: ActionIn):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session["status"] != "ongoing":
        return {"status": session["status"], "message": "Game already finished.", "player_hp": session["player"]["hp"]}

    player = session["player"]
    room = session["current_room"]
    enemy = room.get("enemy")

    if not enemy:
        return {"status": "ongoing", "message": "Room is empty. Go forward to continue.", "player_hp": player["hp"], "enemy": None}

    if payload.action == "attack":
        dmg = roll_player_damage(player["attack"], enemy.get("defense", 0))
        enemy["hp"] -= dmg
        msg = f"You hit the {enemy['name']} for {dmg} damage. "

        if enemy["hp"] > 0:
            edmg = roll_enemy_damage(enemy["attack"], player.get("defense", 0))
            player["hp"] -= edmg
            msg += f"The {enemy['name']} hits you for {edmg} damage."
            if player["hp"] <= 0:
                session["status"] = "dead"
                return {"status": "dead", "message": msg + " You died.", "player_hp": 0, "enemy": enemy}
            return {"status": "ongoing", "message": msg, "player_hp": player["hp"], "enemy": enemy}
        else:
            player["rooms_cleared"] += 1
            player["position"] += 1
            drop_msg = ""
            try:
                loot_res = requests.post(f"{ENEMY_SERVICE_URL}/enemy/loot", json=enemy, timeout=2)
                loot_res.raise_for_status()
                loot = loot_res.json()
                # Potion drop
                if loot.get("drop_potion"):
                    requests.post(f"{INVENTORY_SERVICE_URL}/add_item",
                                  json={"session_id": payload.session_id, "item": "potion"}).raise_for_status()
                    player["inventory"].append("potion")
                    drop_msg += " The enemy dropped a potion!"
                # Gold drop
                gold_amount = loot.get("gold", 0)
                if gold_amount > 0:
                    gold_item = f"gold:{gold_amount}"
                    requests.post(f"{INVENTORY_SERVICE_URL}/add_item",
                                  json={"session_id": payload.session_id, "item": gold_item}).raise_for_status()
                    player["inventory"].append(gold_item)
                    drop_msg += f" You found {gold_amount} gold!"
            except Exception as e:
                drop_msg += " Enemy dropped an item, but inventory-service or enemy-service unreachable."
            msg += f"You killed the {enemy['name']}!{drop_msg}"
            room["enemy"] = None
            return {"status": "cleared", "message": msg, "player_hp": player["hp"], "enemy": None, "room_cleared": True}

    elif payload.action == "run":
        success = random.random() < 0.5
        if success:
            player["position"] += 1
            msg = "You managed to run away."
            room["enemy"] = None
            return {"status": "ongoing", "message": msg, "player_hp": player["hp"], "enemy": None, "room_cleared" : True}
        else:
            edmg = roll_enemy_damage(enemy["attack"], player.get("defense", 0))
            player["hp"] -= edmg
            msg = f"You failed to run. The {enemy['name']} hits you for {edmg} damage."
            if player["hp"] <= 0:
                session["status"] = "dead"
                return {"status": "dead", "message": msg + " You died.", "player_hp": 0, "enemy": enemy}
            return {"status": "ongoing", "message": msg, "player_hp": player["hp"], "enemy": enemy}

    else:
        raise HTTPException(status_code=400, detail="Unknown action. Use 'attack' or 'run'.")

@app.post("/use-item")
def use_item(payload: UseItemIn):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    player = session["player"]
    room = session["current_room"]
    enemy = room.get("enemy")

    # Budujemy request do inventory-service z HP
    request_data = {
        "session_id": payload.session_id,
        "item": payload.item,
        "current_hp": player["hp"],
        "max_hp": player["max_hp"]
    }

    try:
        r = requests.post(f"{INVENTORY_SERVICE_URL}/use_item", json=request_data, timeout=2)
        r.raise_for_status()
        result = r.json()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inventory service error: {e}")

    # Aplikacja efektu
    if "hp_change" in result:
        player["hp"] = min(player["max_hp"], player["hp"] + result["hp_change"])

    msg = result["message"]

    # Jeśli wróg żyje, kontratak
    if enemy and enemy.get("hp", 0) > 0:
        edmg = roll_enemy_damage(enemy["attack"], player.get("defense", 0))
        player["hp"] -= edmg
        msg += f" The {enemy['name']} strikes you for {edmg} damage."
        if player["hp"] <= 0:
            session["status"] = "dead"
            return {"message": msg + " You died.", "player_hp": 0}

    return {
        "message": msg,
        "player_hp": player["hp"],
        "current_hp": player["hp"],
        "max_hp": player["max_hp"],
        "enemy": enemy
    }



@app.post("/forward")
def go_forward_endpoint(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing session_id")

    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    player = session["player"]
    room = session["current_room"]

    if room.get("enemy") is not None:
        return {"message": "Cannot move forward, enemy is alive!"}

    # generujemy nowego wroga
    new_enemy = fetch_enemy_from_service()
    room["enemy"] = new_enemy
    room["description"] = f"You see a {new_enemy['name']}."
    return {"enemy": new_enemy, "description": room["description"]}



@app.get("/next-action")
def next_action(session_id: str):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    player = session["player"]
    room = session["current_room"]

    if session["status"] == "dead":
        return {"message": "You are dead.", "player_hp": player["hp"], "status": "dead"}

    if room.get("enemy") is None:
        return {"message": "Room is empty. Go forward to continue.", "player_hp": player["hp"], "options": ["forward", "inventory"]}
    return {"message": "Choose what to do next.", "player_hp": player["hp"], "options": ["attack", "run", "inventory"]}

@app.get("/state")
def get_state(session_id: str):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"player": session["player"], "current_room": session["current_room"], "status": session["status"]}
