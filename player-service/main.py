from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Dungeon Crawler - Player Service")

PLAYERS = {}

class PlayerCreate(BaseModel):
    name: str

class PlayerState(BaseModel):
    name: str
    level: int
    exp: int
    exp_to_next: int
    hp: int
    max_hp: int
    attack: int
    defense: int

@app.post("/create", response_model=PlayerState)
def create_player(payload: PlayerCreate):
    player = {
        "name": payload.name,
        "level": 1,
        "exp": 0,
        "exp_to_next": 30,
        "hp": 100,        
        "max_hp": 100,
        "attack": 10,
        "defense": 2
    }
    PLAYERS[payload.name] = player
    return player

@app.post("/add_exp")
def add_exp(name: str, exp: int):
    player = PLAYERS.get(name)
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")
    player["exp"] += exp
    leveled_up = False
    old_level = player["level"]
    while player["exp"] >= player["exp_to_next"]:
        player["exp"] -= player["exp_to_next"]
        player["level"] += 1
        player["exp_to_next"] = int(player["exp_to_next"] * 1.5)
        player["max_hp"] += 20
        player["attack"] += 3
        player["defense"] += 2
        leveled_up = True
    
    response = player.copy()
    response["leveled_up"] = leveled_up
    return response

@app.get("/state", response_model=PlayerState)
def get_state(name: str):
    player = PLAYERS.get(name)
    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    return player