from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import requests
import random

app = FastAPI(title="Dungeon Crawler - NPC Service")

INVENTORY_SERVICE_URL = "http://127.0.0.1:8002"
ENEMY_SERVICE_URL = "http://127.0.0.1:8001"

class CityIn(BaseModel):
    session_id: str

class MedicIn(BaseModel):
    session_id: str

class SummonIn(BaseModel):
    session_id: str

class GambleIn(BaseModel):
    session_id: str
    player_choice: str  # "rock", "paper", "scissors"

@app.post("/city")
def enter_city(payload: CityIn):
    # Just a stub, could return available NPCs
    return {"message": "Welcome to the city!", "npcs": ["medic", "summoner", "gambler"]}

@app.post("/npc/medic")
def medic(payload: MedicIn):
    # Check gold in inventory
    res = requests.get(f"{INVENTORY_SERVICE_URL}/inventory/{payload.session_id}")
    res.raise_for_status()
    items = res.json().get("items", [])
    gold = 0
    for item in items:
        if item.startswith("gold x"):
            gold = int(item.split("x")[1])
    if gold < 5:
        return {"message": "Not enough gold for healing."}
    # Remove 5 gold
    for _ in range(5):
        requests.post(f"{INVENTORY_SERVICE_URL}/remove_item", json={"session_id": payload.session_id, "item": "gold:1"})
    # Heal player fully (return signal to game-service to set HP to max)
    return {"message": "You are fully healed!", "heal": "full"}

@app.post("/npc/summoner")
def summoner(payload: SummonIn):
    # Check gold in inventory
    res = requests.get(f"{INVENTORY_SERVICE_URL}/inventory/{payload.session_id}")
    res.raise_for_status()
    items = res.json().get("items", [])
    gold = 0
    for item in items:
        if item.startswith("gold x"):
            gold = int(item.split("x")[1])
    if gold < 5:
        return {"message": "Not enough gold for summoning a hard enemy."}
    # Remove 5 gold
    for _ in range(5):
        requests.post(f"{INVENTORY_SERVICE_URL}/remove_item", json={"session_id": payload.session_id, "item": "gold:1"})
    # Get hard enemy from enemy-service
    res = requests.get(f"{ENEMY_SERVICE_URL}/enemy/hard")
    res.raise_for_status()
    enemy = res.json()
    return {"message": f"A {enemy['name']} appears!", "enemy": enemy}

@app.post("/npc/gambler")
def gambler(payload: GambleIn):
    # Get gold from inventory
    res = requests.get(f"{INVENTORY_SERVICE_URL}/inventory/{payload.session_id}")
    res.raise_for_status()
    items = res.json().get("items", [])
    gold = 0
    for item in items:
        if item.startswith("gold x"):
            gold = int(item.split("x")[1])
    if gold == 0:
        return {"message": "You have no gold to gamble."}
    # Play rock-paper-scissors
    choices = ["rock", "paper", "scissors"]
    npc_choice = random.choice(choices)
    player = payload.player_choice
    win = (
        (player == "rock" and npc_choice == "scissors") or
        (player == "paper" and npc_choice == "rock") or
        (player == "scissors" and npc_choice == "paper")
    )
    if win:
        new_gold = int(gold * 1.5)
        # Remove all gold, add new_gold
        for _ in range(gold):
            requests.post(f"{INVENTORY_SERVICE_URL}/remove_item", json={"session_id": payload.session_id, "item": "gold:1"})
        requests.post(f"{INVENTORY_SERVICE_URL}/add_item", json={"session_id": payload.session_id, "item": f"gold:{new_gold}"})
        return {"message": f"You win! NPC chose {npc_choice}. You now have {new_gold} gold."}
    else:
        # Remove all gold
        for _ in range(gold):
            requests.post(f"{INVENTORY_SERVICE_URL}/remove_item", json={"session_id": payload.session_id, "item": "gold:1"})
        return {"message": f"You lose! NPC chose {npc_choice}. You lost all your gold."}

# You will need to add /enemy/hard endpoint in enemy-service!