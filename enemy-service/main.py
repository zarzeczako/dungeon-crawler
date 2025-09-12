# enemy-service/main.py
import random
from fastapi import FastAPI

app = FastAPI(title="Dungeon Crawler - Enemy Service")

ENEMIES = [
    {"name": "Goblin", "hp": (10, 20), "attack": (3, 6), "defense": (0, 2), "potion_rate": 0.5, "gold_range": (1, 3), "exp": 10},
    {"name": "Kobold", "hp": (8, 16), "attack": (2, 5), "defense": (0, 1), "potion_rate": 0.3, "gold_range": (1, 2), "exp": 8},
    {"name": "Skeleton", "hp": (12, 18), "attack": (4, 7), "defense": (1, 3), "potion_rate": 0.6, "gold_range": (2, 4), "exp": 15},
    {"name": "Orc", "hp": (15, 25), "attack": (5, 9), "defense": (2, 4), "potion_rate": 0.7, "gold_range": (2, 4), "exp": 25},
]

HARD_ENEMIES = [
    {"name": "Dragon", "hp": (50, 80), "attack": (15, 25), "defense": (8, 15), "potion_rate": 0.9, "gold_range": (10, 20), "exp": 100},
    {"name": "Demon Lord", "hp": (60, 100), "attack": (18, 30), "defense": (10, 20), "potion_rate": 0.95, "gold_range": (15, 25), "exp": 150},
]

@app.get("/enemy")
def get_enemy():
    base = random.choice(ENEMIES)
    enemy = {
        "name": base["name"],
        "hp": random.randint(*base["hp"]),
        "attack": random.randint(*base["attack"]),
        "defense": random.randint(*base["defense"]),
        "potion_rate": base["potion_rate"],
        "gold_range": base["gold_range"],
        "exp": base["exp"]
    }
    return enemy

@app.post("/enemy/loot")
def enemy_loot(enemy: dict):
    drop_potion = random.random() < enemy.get("potion_rate", 0)
    gold_min, gold_max = enemy.get("gold_range", (1, 1))
    gold = random.randint(gold_min, gold_max)
    return {"drop_potion": drop_potion, "gold": gold}

@app.get("/enemy/hard")
def get_hard_enemy():
    base = random.choice(HARD_ENEMIES)
    enemy = {
        "name": base["name"],
        "hp": random.randint(*base["hp"]),
        "attack": random.randint(*base["attack"]),
        "defense": random.randint(*base["defense"]),
        "potion_rate": base["potion_rate"],
        "gold_range": base["gold_range"],
        "exp": base["exp"]
    }
    return enemy