

- **`Assets/!ProjectName/`** – Root folder for all custom assets.  
    _Names starting with “!” keep the project’s folders at the top of Unity’s Asset window._
    
    - **`Scripts/`** – C# code.
        
        - **`Core/`** – Application‑level managers.
            
            - **`GameManager.cs`** – Singleton that controls the game’s state machine (menus, gameplay, pause, game over) and orchestrates level transitions.
                
            - **`InputManager.cs`** – Encapsulates Unity’s input system, exposing re‑mappable actions and events.
                
            - **`AudioManager.cs`** – Handles music and sound‑effects playback and exposes volume controls for the settings menu.
                
            - **`SaveManager.cs`** – Reads/writes player progress (unlocked levels, settings) to JSON or `PlayerPrefs`.
                
        - **`GameLogic/`** – Core gameplay classes.
            
            - **`LevelManager.cs`** – Loads level data from JSON/`LevelData` assets, spawns grid tiles, obstacles and collectibles, and checks win/fail conditions.
                
            - **`Grid.cs`** – Logical grid representation; converts between grid and world coordinates and optionally implements path‑finding (A*).
                
            - **`PlayerController.cs`** – Handles physics and animation for the cube; forwards input to the state machine.
                
            - **`PlayerStateMachine.cs`** – Finite state machine controlling `Idle`, `Moving`, `Jumping`, `Falling`, and `Dead` states.
                
            - **`CollectibleItem.cs`** – Base class for pickups; triggers coin/material events and returns itself to the object pool.
                
            - **`Coin.cs`**, **`MaterialItem.cs`** – Derive from `CollectibleItem`, representing coins and required materials.
                
            - **`Obstacle.cs`** – Abstract base class for interactive obstacles with virtual methods like `Activate`/`Deactivate`.
                
                - **`SlopeObstacle.cs`**, **`SlidingPlatform.cs`**, **`RotatingObstacle.cs`**, **`FallingPlatform.cs`** – Derived obstacle behaviours.
                    
            - **`ObjectPool.cs`** – Generic object pooling system that pre‑instantiates collectibles or obstacles to reduce runtime allocation.
                
            - **`ObstacleFactory.cs`** – Creates obstacle instances based on type definitions in level data.
                
        - **`UI/`** – User interface controllers.
            
            - **`UIManager.cs`** – Manages high‑level UI screens (main menu, level select, settings, pause, HUD).
                
            - **`HUDController.cs`** – Subscribes to timer and collection events and updates the HUD counters and countdown.
                
            - **`LevelSelectionMenu.cs`** – Populates level buttons and locks/unlocks them based on saved progress.
                
            - **`SettingsMenu.cs`** – Allows players to adjust audio volumes and re‑map controls.
                
            - **`PauseMenu.cs`** – Displays pause options and resumes or restarts the level.
                
        - **`Data/`** – ScriptableObject definitions.
            
            - **`LevelData.cs`** – Serializable container for level grid dimensions, start/goal positions, lists of coins/materials, and obstacle definitions.
                
            - **`GameEvent.cs`** – Base ScriptableObject event used in the observer/event system.
                
            - **`GameEventListener.cs`** – MonoBehaviour that subscribes to `GameEvent` and invokes UnityEvents when events are raised.
                
            - **`FloatVariable.cs`**, **`IntVariable.cs`** – ScriptableObject wrappers for shared runtime variables (timer, collected count) to decouple components.
                
    - **`Data/Levels/`** – JSON files or converted `LevelData` assets for each of the 20 levels.
        
    - **`Prefabs/`** – Unity prefabs.
        
        - **`Player.prefab`** – Cube model with `PlayerController`, collider and rigidbody attached.
            
        - **`Obstacles/`** – Prefabs for each obstacle type.
            
        - **`Collectibles/`** – Prefabs for coins and required materials.
            
        - **`UI/`** – Prefabs for HUD elements and menu panels to streamline UI composition.
            
    - **`Art/`** – Models, textures, materials and visual effects. Group similar assets (models, textures, materials) rather than scattering them in character‑specific subfolders.
        
    - **`Audio/`** – Music and sound‑effect clips.
        
    - **`Scenes/`** – Unity scene files.
        
        - **`MainMenu.unity`**, **`LevelSelection.unity`**, **`Settings.unity`** – Distinct scenes for menus.
            
        - **`LevelTemplate.unity`** – Scene containing only a camera, lighting and an empty root for spawning a level; the `LevelManager` populates it from level data.
            
        - Optionally separate scenes for each level if you prefer static layouts rather than data‑driven spawning.
            
