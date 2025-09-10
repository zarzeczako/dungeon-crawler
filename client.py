import requests

GAME_URL = "http://127.0.0.1:8000"
INVENTORY_URL = "http://127.0.0.1:8002"

def start_game():
    name = input("Enter your hero's name: ") or "Anon"
    res = requests.post(f"{GAME_URL}/start", json={"player": name})
    res.raise_for_status()
    data = res.json()
    print(data["message"])
    print("First room:", data["room"]["description"])
    return data["session_id"]

def show_inventory(session_id):
    res = requests.get(f"{INVENTORY_URL}/inventory/{session_id}")
    if res.status_code == 404:
        print("Inventory not found.")
        return []
    res.raise_for_status()
    items = res.json().get("items", [])
    if not items:
        print("Your inventory is empty.")
    else:
        print("Your inventory:")
        for i, item in enumerate(items, 1):
            print(f"  {i}. {item}")
    return items

def get_state(session_id):
    res = requests.get(f"{GAME_URL}/state", params={"session_id": session_id})
    res.raise_for_status()
    return res.json()

def use_item(session_id):
    items = show_inventory(session_id)
    if not items:
        return
    print("Enter 0 to cancel.")
    choice = input("Select item number to use: ").strip()
    if choice == "0":
        print("Cancelled.")
        return
    if not choice.isdigit() or int(choice) < 1 or int(choice) > len(items):
        print("\nInvalid choice")
        return
    item = items[int(choice)-1]
    res = requests.post(f"{GAME_URL}/use-item", json={"session_id": session_id, "item": item})
    if res.status_code in (400, 404):
        print(res.json().get("detail", "Error"))
        return
    res.raise_for_status()
    data = res.json()
    print(data["message"])
    print(f"HP: {data['current_hp']}/{data['max_hp']}")

def go_forward(session_id):
    res = requests.post(f"{GAME_URL}/forward", json={"session_id": session_id})
    res.raise_for_status()
    data = res.json()
    if data.get("enemy"):
        print("New enemy appears:", data["description"])
    else:
        print("No enemy spawned.")

def show_stats(session_id):
    res = requests.get(f"{GAME_URL}/state", params={"session_id": session_id})
    res.raise_for_status()
    data = res.json()
    stats = data["player"]
    print("\n--- Player Stats ---")
    print(f"Name: {stats['name']}")
    print(f"Level: {stats['level']}")
    print(f"EXP: {stats['exp']} / {stats['exp_to_next']}")
    print(f"HP: {stats['hp']} / {stats['max_hp']}")
    print(f"Attack: {stats['attack']}")
    print(f"Defense: {stats['defense']}")
    print("--------------------")

def game_loop(session_id):
    while True:
        state = get_state(session_id)
        player_hp = state["player"]["hp"]
        room_desc = state["current_room"].get("description", "")
        status = state["status"]
        enemy = state["current_room"].get("enemy")
        enemy_alive = enemy and enemy.get("hp", 0) > 0

        if status == "dead":
            print("💀 You died!")
            break

        print(f"\nCurrent room: {room_desc}")
        

        if enemy_alive:
            action = input("\nWhat do you do? (attack/run/inventory/quit): ").strip().lower()
        else:
            print("Room is empty. Options: forward / inventory / quit")
            action = input("Select action: ").strip().lower()

        if action == "quit":
            print("You gave up.")
            break
        elif action == "inventory":
            use_item(session_id)
            continue
        elif action == "forward":
            if enemy_alive:
                print("Cannot move forward, enemy is alive!")
                continue
            go_forward(session_id)
            continue
        elif action not in ("attack", "run"):
            print("Unknown action")
            continue

        # Attack/run only if enemy exists
        if not enemy_alive:
            print("No enemy to interact with.")
            continue

        res = requests.post(f"{GAME_URL}/action", json={"session_id": session_id, "action": action})
        if res.status_code == 404:
            print("Game session not found")
            break
        res.raise_for_status()
        data = res.json()

        print("\n---")
        print(data["message"])
        print(f"Your HP: {data['player_hp']}")

        # If room cleared, force forward option
        if data.get("room_cleared"):
            while True:
                print("\nWhat do you want to do next?")
                print("1. Go forward")
                print("2. Check inventory")
                print("3. Stats")
                print("4. Quit")
                choice = input("Select option (1-4): ").strip()
                if choice == "1":
                    go_forward(session_id)
                    break
                elif choice == "2":
                    use_item(session_id)
                elif choice == "3":
                    show_stats(session_id)
                elif choice == "4":
                    print("You gave up.")
                    exit()
                else:
                    print("\nInvalid choice")

        if data["status"] == "dead":
            print("💀 You died!")
            break

if __name__ == "__main__":
    sid = start_game()
    game_loop(sid)
