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
PLAYER_SERVICE_URL = os.getenv("PLAYER_SERVUCE_URL", "http://127.0.0.1:8003")
NPC_SERVICE_URL = os.getenv("NPC_SERVICE_URL", "http://127.0.0.1:8004")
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
    exp: Optional[int] = None
    level: Optional[int] = None

class UseItemIn(BaseModel):
    session_id: str
    item: str

# --- HELPERS ---
def fetch_player_stats(player_name: str):
    res = requests.get(f"{PLAYER_SERVICE_URL}/state", params={"name": player_name}, timeout=2)
    res.raise_for_status()
    return res.json()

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
    player_name = payload.player

    # Create player in player-service ONLY ONCE
    try:
        res = requests.post(f"{PLAYER_SERVICE_URL}/create", json={"name": player_name}, timeout=2)
        res.raise_for_status()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Player service error: {e}")

    enemy = fetch_enemy_from_service()
    room = {"type": "enemy", "enemy": enemy, "description": f"You see a {enemy['name']}."}
    SESSIONS[session_id] = {
        "player_name": player_name,
        "current_hp": None,  # will be set after fetching stats
        "position": 0,
        "rooms_cleared": 0,
        "inventory": [],
        "current_room": room,
        "status": "ongoing"
    }

    # Set current HP from player-service
    stats = fetch_player_stats(player_name)
    SESSIONS[session_id]["current_hp"] = stats["hp"]

    init_inventory(session_id)

    return {"session_id": session_id, "message": f"Welcome, {player_name}!", "room": room}

@app.post("/action", response_model=ActionOut)
def do_action(payload: ActionIn):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session["status"] != "ongoing":
        stats = fetch_player_stats(session["player_name"])
        return {"status": session["status"], "message": "Game already finished.", "player_hp": stats["hp"], "exp": stats["exp"], "level": stats["level"]}

    player_name = session["player_name"]
    stats = fetch_player_stats(player_name)
    room = session["current_room"]
    enemy = room.get("enemy")

    if not enemy:
        return {"status": "ongoing", "message": "Room is empty. Go forward to continue.", "player_hp": stats["hp"], "enemy": None, "exp": stats["exp"], "level": stats["level"]}

    if payload.action == "attack":
        dmg = roll_player_damage(stats["attack"], enemy.get("defense", 0))
        enemy["hp"] -= dmg
        msg = f"You hit the {enemy['name']} for {dmg} damage. "

        if enemy["hp"] > 0:
            edmg = roll_enemy_damage(enemy["attack"], stats["defense"])
            session["current_hp"] = max(0, session["current_hp"] - edmg)
            msg += f"The {enemy['name']} hits you for {edmg} damage."
            if session["current_hp"] <= 0:
                session["status"] = "dead"
                return {"status": "dead", "message": msg + " You died.", "player_hp": 0, "enemy": enemy, "exp": stats["exp"], "level": stats["level"]}
            return {"status": "ongoing", "message": msg, "player_hp": session["current_hp"], "enemy": enemy, "exp": stats["exp"], "level": stats["level"]}
        else:
            session["rooms_cleared"] += 1
            session["position"] += 1
            drop_msg = ""
            try:
                loot_res = requests.post(f"{ENEMY_SERVICE_URL}/enemy/loot", json=enemy, timeout=2)
                loot_res.raise_for_status()
                loot = loot_res.json()
                # Potion drop
                if loot.get("drop_potion"):
                    requests.post(f"{INVENTORY_SERVICE_URL}/add_item",
                                  json={"session_id": payload.session_id, "item": "potion"}).raise_for_status()
                    drop_msg += " The enemy dropped a potion!"
                # Gold drop
                gold_amount = loot.get("gold", 0)
                if gold_amount > 0:
                    gold_item = f"gold:{gold_amount}"
                    requests.post(f"{INVENTORY_SERVICE_URL}/add_item",
                                  json={"session_id": payload.session_id, "item": gold_item}).raise_for_status()
                    drop_msg += f" You found {gold_amount} gold!"
                # EXP drop (only ONCE!)
                exp_amount = enemy.get("exp", 0)
                exp_res = requests.post(f"{PLAYER_SERVICE_URL}/add_exp", params={"name": player_name, "exp": exp_amount})
                exp_res.raise_for_status()
                new_stats = exp_res.json()
                drop_msg += f" You gained {exp_amount} EXP!"
                if new_stats.get("leveled_up"):
                    drop_msg += f" Congratulations! You reached level {new_stats['level']}!"
                    # Only update max_hp, and clamp current_hp if needed
                    max_hp = new_stats["max_hp"]
                    session["current_hp"] = min(session["current_hp"], max_hp)
                # Do NOT overwrite current_hp with stats["hp"]!
            except Exception as e:
                drop_msg += " Enemy dropped an item, but inventory-service, enemy-service, or player-service unreachable."
            msg += f"You killed the {enemy['name']}!{drop_msg}"
            room["enemy"] = None
            return {
                "status": "cleared",
                "message": msg,
                "player_hp": session["current_hp"],
                "enemy": None,
                "room_cleared": True,
                "exp": new_stats["exp"],
                "level": new_stats["level"]
            }

    elif payload.action == "run":
        success = random.random() < 0.5
        if success:
            session["position"] += 1
            msg = "You managed to run away."
            room["enemy"] = None
            return {"status": "ongoing", "message": msg, "player_hp": session["current_hp"], "enemy": None, "room_cleared" : True, "exp": stats["exp"], "level": stats["level"]}
        else:
            edmg = roll_enemy_damage(enemy["attack"], stats["defense"])
            session["current_hp"] = max(0, session["current_hp"] - edmg)
            msg = f"You failed to run. The {enemy['name']} hits you for {edmg} damage."
            if session["current_hp"] <= 0:
                session["status"] = "dead"
                return {"status": "dead", "message": msg + " You died.", "player_hp": 0, "enemy": enemy, "exp": stats["exp"], "level": stats["level"]}
            return {"status": "ongoing", "message": msg, "player_hp": session["current_hp"], "enemy": enemy, "exp": stats["exp"], "level": stats["level"]}

    else:
        raise HTTPException(status_code=400, detail="Unknown action. Use 'attack' or 'run'.")

@app.post("/use-item")
def use_item(payload: UseItemIn):
    session = SESSIONS.get(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    player_name = session["player_name"]
    stats = fetch_player_stats(player_name)
    current_hp = session["current_hp"]
    max_hp = stats["max_hp"]

    res = requests.post(
        f"{INVENTORY_SERVICE_URL}/use_item",
        json={
            "session_id": payload.session_id,
            "item": payload.item,
            "current_hp": current_hp,
            "max_hp": max_hp
        }
    )
    if res.status_code != 200:
        raise HTTPException(status_code=res.status_code, detail=res.json().get("detail", "Inventory error"))
    data = res.json()
    actual_restore = min(data["hp_change"], max_hp - current_hp) if data["item_removed"] else 0
    if payload.item.startswith("potion") and data["item_removed"]:
        session["current_hp"] = min(current_hp + data["hp_change"], max_hp)
        message = f"Potion used! Restores {actual_restore} HP."
    else:
        message = data["message"]

    # If in battle, enemy attacks after potion use
    room = session["current_room"]
    enemy = room.get("enemy")
    enemy_attack_msg = ""
    if enemy and enemy.get("hp", 0) > 0:
        edmg = roll_enemy_damage(enemy["attack"], stats["defense"])
        session["current_hp"] = max(0, session["current_hp"] - edmg)
        enemy_attack_msg = f"\nThe {enemy['name']} hits you for {edmg} damage."
        message += enemy_attack_msg

    return {
        "message": message,
        "current_hp": session["current_hp"],
        "max_hp": max_hp
    }



@app.post("/city")
def go_to_city(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing session_id")
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    # Set current room to city
    session["current_room"] = {"type": "city", "description": "You arrive in the city. Meet the NPCs!"}
    return requests.post(f"{NPC_SERVICE_URL}/city", json={"session_id": session_id}).json()

@app.post("/npc/medic")
def npc_medic(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    res = requests.post(f"{NPC_SERVICE_URL}/npc/medic", json={"session_id": session_id})
    data = res.json()
    if data.get("heal") == "full":
        player_name = session["player_name"]
        stats = fetch_player_stats(player_name)
        session["current_hp"] = stats["max_hp"]
    return data

@app.post("/npc/summoner")
def npc_summoner(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    res = requests.post(f"{NPC_SERVICE_URL}/npc/summoner", json={"session_id": session_id})
    data = res.json()
    # Set hard enemy as current room enemy
    if "enemy" in data:
        session["current_room"] = {
            "type": "enemy",
            "enemy": data["enemy"],
            "description": f"You see a {data['enemy']['name']} (hard enemy)."
        }
    return data

@app.post("/npc/gambler")
def npc_gambler(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    player_choice = payload.get("player_choice")
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    res = requests.post(f"{NPC_SERVICE_URL}/npc/gambler", json={"session_id": session_id, "player_choice": player_choice})
    return res.json()

@app.post("/forward")
def go_forward_endpoint(payload: dict = Body(...)):
    session_id = payload.get("session_id")
    if not session_id:
        raise HTTPException(status_code=400, detail="Missing session_id")
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    room = session["current_room"]

    # If in city, always spawn a new enemy when going forward
    if room.get("type") == "city":
        new_enemy = fetch_enemy_from_service()
        session["current_room"] = {"type": "enemy", "enemy": new_enemy, "description": f"You see a {new_enemy['name']}."}
        return {"enemy": new_enemy, "description": session["current_room"]["description"]}

    # If enemy is alive, can't go forward
    if room.get("enemy") is not None and room["enemy"].get("hp", 0) > 0:
        return {"message": "Cannot move forward, enemy is alive!"}

    # Randomly send player to city every 3 rooms
    if session["rooms_cleared"] > 0 and session["rooms_cleared"] % 3 == 0:
        session["current_room"] = {"type": "city", "description": "You arrive in the city. Meet the NPCs!"}
        return {"message": "You arrive in the city!", "room": session["current_room"]}

    # Otherwise, spawn a new enemy
    new_enemy = fetch_enemy_from_service()
    session["current_room"] = {"type": "enemy", "enemy": new_enemy, "description": f"You see a {new_enemy['name']}."}
    return {"enemy": new_enemy, "description": session["current_room"]["description"]}

@app.get("/next-action")
def next_action(session_id: str):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    player_name = session["player_name"]
    stats = fetch_player_stats(player_name)
    room = session["current_room"]

    if session["status"] == "dead":
        return {"message": "You are dead.", "player_hp": session["current_hp"], "status": "dead"}

    if room.get("enemy") is None:
        return {"message": "Room is empty. Go forward to continue.", "player_hp": session["current_hp"], "options": ["forward", "inventory"]}
    return {"message": "Choose what to do next.", "player_hp": session["current_hp"], "options": ["attack", "run", "inventory"]}

@app.get("/state")
def get_state(session_id: str):
    session = SESSIONS.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    player_name = session["player_name"]
    stats = fetch_player_stats(player_name)
    # Always show current HP from session!
    stats["hp"] = session["current_hp"]
    return {
        "player": stats,
        "current_room": session["current_room"],
        "status": session["status"],
        "current_hp": session["current_hp"]
    }
