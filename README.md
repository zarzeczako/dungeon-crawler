# Dungeon Crawler

A simple Python dungeon crawler game using microservices architecture.

## Overview

This project is a text-based dungeon crawler game built with Python. The game logic is split into several microservices, each responsible for a specific part of the game:

- **Game Service:** Handles player actions, game state, and room/enemy interactions.
- **Enemy Service:** Manages enemy generation and loot logic.
- **Inventory Service:** Manages player inventory, item usage, and aggregation.

Communication between services is done via HTTP APIs using FastAPI.

## Features

- Fight various enemies, each with unique stats and loot rates.
- Collect potions and gold as loot.
- Use potions to heal; gold is for collecting only.
- Inventory automatically aggregates gold and potions.
- Microservices architecture for scalability and separation of concerns.

## Structure

```
dungeon-crawler/
│
├── client.py                # Command-line game client
├── game-service/
│   └── main.py              # Game logic and API
├── enemy-service/
│   └── main.py              # Enemy logic and API
├── inventory-service/
│   └── main.py              # Inventory logic and API
└── README.md
```

## How to Run

1. **Install dependencies**  
   Each service requires FastAPI and Uvicorn. Install them in your environment:
   ```
   pip install fastapi uvicorn requests
   ```

2. **Start the microservices**  
   Open three terminals and run each service:
   ```
   # Game Service
   uvicorn game-service.main:app --port 8000

   # Enemy Service
   uvicorn enemy-service.main:app --port 8001

   # Inventory Service
   uvicorn inventory-service.main:app --port 8002
   ```

3. **Start the game client**
   ```
   python client.py
   ```

## How to Play

- Enter your hero's name.
- Choose actions: attack, run, use inventory, or quit.
- Defeat enemies, collect loot, and progress through rooms.
- Use potions to heal. Gold cannot be used, only collected.

## Contributing

Feel free to fork and submit pull requests!

##
