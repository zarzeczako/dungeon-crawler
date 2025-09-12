from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List

app = FastAPI(title="Dungeon Crawler - Inventory Service")

# session_id -> list of items
INVENTORY_STORE = {}

class AddItemIn(BaseModel):
    session_id: str
    item: str

class InventoryOut(BaseModel):
    items: List[str]

class UseItemIn(BaseModel):
    session_id: str
    item: str
    current_hp: int
    max_hp: int

class UseItemOut(BaseModel):
    message: str
    hp_change: int = 0
    item_removed: bool = False

class CreateSessionIn(BaseModel):
    session_id: str

@app.get("/inventory/{session_id}", response_model=InventoryOut)
def get_inventory(session_id: str):
    items = INVENTORY_STORE.get(session_id, [])
    gold_total = 0
    potion_total = 0
    other_items = []
    for item in items:
        if item.startswith("gold:"):
            try:
                gold_total += int(item.split(":")[1])
            except Exception:
                continue
        elif item == "potion":
            potion_total += 1
        else:
            other_items.append(item)
    result = []
    if gold_total > 0:
        result.append(f"gold x{gold_total}")
    if potion_total > 0:
        result.append(f"potion x{potion_total}" if potion_total > 1 else "potion")
    result.extend(other_items)
    return {"items": result}

@app.post("/add_item")
def add_item(payload: AddItemIn):
    if payload.session_id not in INVENTORY_STORE:
        INVENTORY_STORE[payload.session_id] = []
    INVENTORY_STORE[payload.session_id].append(payload.item)
    return {"message": f"{payload.item} added to inventory."}

@app.post("/remove_item")
def remove_item(payload: AddItemIn):
    items = INVENTORY_STORE.get(payload.session_id, [])
    if payload.item.startswith("gold:"):
        try:
            gold_to_remove = int(payload.item.split(":")[1])
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid gold format")
        gold_items = [item for item in items if item.startswith("gold:")]
        total_gold = sum(int(item.split(":")[1]) for item in gold_items)
        if total_gold < gold_to_remove:
            raise HTTPException(status_code=400, detail="Not enough gold")
        # Remove gold by decrementing gold items
        gold_left = gold_to_remove
        new_items = []
        for item in items:
            if item.startswith("gold:") and gold_left > 0:
                amount = int(item.split(":")[1])
                if amount <= gold_left:
                    gold_left -= amount
                    continue  # Remove this item
                else:
                    new_items.append(f"gold:{amount - gold_left}")
                    gold_left = 0
            else:
                new_items.append(item)
        INVENTORY_STORE[payload.session_id] = new_items
        return {"message": f"{payload.item} removed from inventory."}
    # Non-gold items
    if payload.item in items:
        items.remove(payload.item)
        return {"message": f"{payload.item} removed from inventory."}
    raise HTTPException(status_code=400, detail="Item not found")

@app.post("/use_item", response_model=UseItemOut)
def use_item(payload: UseItemIn):
    items = INVENTORY_STORE.get(payload.session_id, [])
    # Accept "gold", "gold xN", or any "gold:*"
    if payload.item.startswith("gold"):
        gold_items = [item for item in items if item.startswith("gold:")]
        if not gold_items:
            raise HTTPException(status_code=400, detail="You don't have any gold.")
        return {
            "message": "You can't use gold here!",
            "hp_change": 0,
            "item_removed": False
        }
    # Accept "potion" or "potion xN"
    if payload.item.startswith("potion"):
        if items.count("potion") == 0:
            raise HTTPException(status_code=400, detail="You don't have that item.")
        if payload.current_hp >= payload.max_hp:
            return {
                "message": "You are already at full health. Potion not used.",
                "hp_change": 0,
                "item_removed": False
            }
        else:
            items.remove("potion")
            return {
                "message": "Potion used! Restores 20 HP.",
                "hp_change": 20,
                "item_removed": True
             }
    raise HTTPException(status_code=400, detail="Unknown item")

@app.post("/create_session")
def create_session(payload: CreateSessionIn):
    session_id = payload.session_id
    if session_id not in INVENTORY_STORE:
        INVENTORY_STORE[session_id] = []
    return {"message": f"Session {session_id} created."}
