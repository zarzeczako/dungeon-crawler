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
    if payload.item in items:
        items.remove(payload.item)
        return {"message": f"{payload.item} removed from inventory."}
    raise HTTPException(status_code=400, detail="Item not found")

@app.post("/use_item", response_model=UseItemOut)
def use_item(payload: UseItemIn):
    items = INVENTORY_STORE.get(payload.session_id, [])
    # Accept "gold", "gold xN", or any "gold:*"
    if payload.item.startswith("gold"):
        # Find any gold in inventory
        gold_items = [item for item in items if item.startswith("gold:")]
        if not gold_items:
            raise HTTPException(status_code=400, detail="You don't have any gold.")
        return {
            "message": "You can't use gold here!",
            "hp_change": 0,
            "item_removed": False
        }
    if payload.item == "potion":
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
    if payload.item not in items:
        raise HTTPException(status_code=400, detail="You don't have that item.")
    raise HTTPException(status_code=400, detail="Unknown item")
