import requests

GAME_URL = "http://127.0.0.1:8000"
INVENTORY_URL = "http://127.0.0.1:8002"
NPC_URL = "http://127.0.0.1:8004"  # Add NPC service URL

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
    elif data.get("room") and data["room"].get("type") == "city":
        # forward can return a city
        print("You arrived in the city.")
    else:
        print("No enemy spawned.")

def format_enemy_stats(enemy):
    return (
        f"Name: {enemy['name']}\n"
        f"HP: {enemy['hp']}\n"
        f"Attack: {enemy['attack']}\n"
        f"Defense: {enemy['defense']}\n"
        f"Potion Drop Rate: {int(enemy['potion_rate']*100)}%\n"
        f"Gold Range: {enemy['gold_range'][0]} - {enemy['gold_range'][1]}\n"
        f"EXP: {enemy['exp']}"
    )

# --- Nowa funkcja do Summonera (bez forward) ---
def summon_boss_and_fight(session_id):
    """
    Wywołuje /npc/summoner. Jeśli odpowiedź zawiera 'enemy' — wypisuje staty i zwraca True.
    Nie robi żadnego /forward (backend ustawia current_room na tego bossa).
    """
    res = requests.post(f"{GAME_URL}/npc/summoner", json={"session_id": session_id})
    res.raise_for_status()
    data = res.json()
    enemy = data.get("enemy")
    # Komunikat o NPC (np. "A Demon Lord appears!")
    if data.get("message"):
        print(data["message"])
    if enemy:
        print("Hard enemy stats:\n" + format_enemy_stats(enemy))
        return True
    return False

def go_to_city(session_id):
    """
    Wchodzi do miasta, steruje menu NPC. Jeśli Summoner przywołał bossa,
    zwraca string "summoner". W przeciwnym razie zwraca None.
    """
    res = requests.post(f"{GAME_URL}/city", json={"session_id": session_id})
    res.raise_for_status()
    data = res.json()
    if data.get("message"):
        print(data["message"])

    while True:
        print("\nCity NPCs:")
        print("1. Medic (heal for 5 gold)")
        print("2. Summoner (fight hard enemy)")
        print("3. Gambler (rock-paper-scissors for all gold)")
        print("4. Leave city")
        choice = input("Choose NPC (1-4): ").strip()
        if choice == "1":
            res = requests.post(f"{GAME_URL}/npc/medic", json={"session_id": session_id})
            res.raise_for_status()
            print(res.json().get("message", ""))
        elif choice == "2":
            try:
                summoned = summon_boss_and_fight(session_id)
            except requests.HTTPError as e:
                print("Error calling summoner:", e)
                summoned = False
            if summoned:
                # Jeśli Summoner przywołał bossa, wychodzimy od razu — main loop zobaczy enemy.
                return "summoner"
            else:
                # Summoner nie przywołał (np. brak środków) — wracamy do menu miasta
                continue
        elif choice == "3":
            player_choice = input("Rock, paper, or scissors? ").strip().lower()
            if player_choice not in ("rock", "paper", "scissors"):
                print("Invalid choice.")
                continue
            res = requests.post(f"{GAME_URL}/npc/gambler", json={"session_id": session_id, "player_choice": player_choice})
            res.raise_for_status()
            print(res.json().get("message", ""))
        elif choice == "4":
            print("Leaving city...")
            return None
        else:
            print("Invalid choice.")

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
        room_type = state["current_room"].get("type", "enemy")
        enemy = state["current_room"].get("enemy")
        enemy_alive = enemy and enemy.get("hp", 0) > 0

        if status == "dead":
            print("💀 You died!")
            break

        print(f"\nCurrent room: {room_desc}")

        # Jeśli jesteśmy w mieście -> obsłuż menu miasta
        if room_type == "city":
            city_result = go_to_city(session_id)
            # Jeśli Summoner przywołał bossa, po wyjściu z miasta od razu kontynuujemy (następna iteracja wykryje enemy)
            continue

        if enemy_alive:
            action = input("\nWhat do you do? (attack/run/inventory/city/quit): ").strip().lower()
        else:
            print("Room is empty. Options: forward / inventory / city / quit")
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
        elif action == "city":
            if enemy_alive:
                print("Cannot go to city, enemy is alive!")
                continue
            city_result = go_to_city(session_id)
            # jeśli Summoner przywołał bossa, pętla przejdzie do następnej iteracji i wykryje enemy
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

        # If room cleared, force forward option (menu)
        if data.get("room_cleared"):
            summoned_from_city = False
            while True:
                print("\nWhat do you want to do next?")
                print("1. Go forward")
                print("2. Check inventory")
                print("3. Stats")
                print("4. Go to city")
                print("5. Quit")
                choice = input("Select option (1-5): ").strip()
                if choice == "1":
                    go_forward(session_id)
                    break
                elif choice == "2":
                    use_item(session_id)
                elif choice == "3":
                    show_stats(session_id)
                elif choice == "4":
                    # Jeśli wejdziemy do miasta i Summoner przywoła bossa, chcemy natychmiast wyjść z tego menu
                    city_result = go_to_city(session_id)
                    if city_result == "summoner":
                        summoned_from_city = True
                        break  # wyjdź z menu room_cleared — main loop wykryje teraz enemy
                    # inaczej zostań w menu room_cleared
                elif choice == "5":
                    print("You gave up.")
                    exit()
                else:
                    print("\nInvalid choice")
            if summoned_from_city:
                # wróć do głównej pętli — teraz current_room to enemy ustawiony przez Summonera
                continue

        if data["status"] == "dead":
            print("💀 You died!")
            break

if __name__ == "__main__":
    sid = start_game()
    game_loop(sid)
