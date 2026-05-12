 ##1- Mental Model
 
 ## 1. Concept(s)

This module introduces the **mental model** that underpins the Unity engine. Understanding how the engine represents and stores game worlds is essential for both game development and viewer/simulation applications. Unity’s model centres on **Scenes**, **GameObjects**, **Components** and **Prefabs**:

- **Scenes** – A scene is a container that holds the environment, menus and objects for a particular level or segment of an application. Unity’s manual notes that a scene contains the environments and menus of a game and that each scene file acts as a unique level where you place environments, obstacles and decorations. Scenes are saved as assets in the project’s `Assets` folder and can be opened by double‑clicking them in the Project window.
    
- **GameObjects** – Unity’s basic building block. A GameObject is an empty container that exists in a scene; its appearance and behaviour are defined by the components attached to it. The manual describes GameObjects as the fundamental objects in scenes and notes that their functionality is defined by the Components attached to them.
    
- **Components** – Components are functional pieces attached to GameObjects. Examples include built‑in components (Transform, MeshRenderer, Rigidbody) and your own `MonoBehaviour` scripts. They determine how a GameObject looks and behaves. You can add components at runtime using `AddComponent<T>` and remove them with `Object.Destroy`.
    
- **Prefabs** – Prefabs are assets that store a GameObject complete with its components and property values. They act as templates from which you can create new instances in a scene. When you modify a prefab asset, Unity updates all instances automatically, making them ideal for reusing GameObjects across scenes and for runtime instantiation. Common uses include environmental assets, NPCs, projectiles and player characters.
    
- **Serialization** – Unity uses a custom serialization system to save scenes, prefabs and script fields. This system powers the Inspector and instantiation: a prefab is essentially a serialized data stream of one or more GameObjects. For a field to be serialized and editable in the Inspector it must be public or marked with `[SerializeField]`, and cannot be static, const or readonly.
    
- **Script lifecycle** – Unity calls event functions on active `MonoBehaviour` scripts in a defined order. `Awake` is called before `Start` and after a prefab is instantiated. `Start` runs before the first frame update. During runtime, `Update` is called once per frame, `FixedUpdate` runs on a fixed timer (for physics) and may be called multiple times per frame, and `LateUpdate` runs after all `Update` methods have finished. Understanding when each function runs is essential for deterministic behaviour and separation of physics and frame‑rate‑dependent logic.
![[Pasted image 20260123210834.png]]
![[Pasted image 20260123210850.png]]




## Update ORder

**Fixed Update** : more frequentky  than updatre. It can be called multiple times per frame, if the frame rate is low and it may not be called between frames at all if the frame rate is high. All physics calculations and updates occur immediately after **FixedUpdate**. When applying movement calculations inside **FixedUpdate**, you do not need to multiply your values by **Time.deltaTime**. This is because **FixedUpdate** is called on a reliable timer, independent of the frame rate.

**Update:** **Update** is called once per frame. It is the main workhorse function for frame updates.

**LateUpdate:** **LateUpdate** is called once per frame, after **Update** has finished. Any calculations that are performed in **Update** will have completed when **LateUpdate** begins. A common use for **LateUpdate** would be a following third-person camera. If you make your character move and turn inside **Update**, you can perform all camera movement and rotation calculations in **LateUpdate**. This will ensure that the character has moved completely before the camera tracks its position.



## ## Animation update loop

Below are **3 simple mini-examples**:

1. State callbacks (`OnStateEnter/Update/Exit`)
    
2. State machine callbacks (`OnStateMachineEnter/Exit`)
    
3. Root Motion (`OnAnimatorMove`)
    
4. IK (`OnAnimatorIK`)
    
5. Animation Events (“Fire Animation Events”)
    

---

## 1) Example: `OnStateEnter / OnStateUpdate / OnStateExit`

**Goal:** Print logs when you enter/exit a state like “Run”.

### Steps

1. In Animator, click a State (e.g. “Run”).
    
2. In Inspector, **Add Behaviour** → choose `LogStateBehaviour` (script below).
    
3. Press Play and transition into/out of “Run”.
    

### Script

```csharp
using UnityEngine;

public class LogStateBehaviour : StateMachineBehaviour
{
    public override void OnStateEnter(Animator animator, AnimatorStateInfo stateInfo, int layerIndex)
    {
        Debug.Log($"ENTER state: {stateInfo.shortNameHash} on {animator.gameObject.name}");
    }

    public override void OnStateUpdate(Animator animator, AnimatorStateInfo stateInfo, int layerIndex)
    {
        // This runs every frame while the state is active
        // Debug.Log("UPDATE state"); // (careful: spams)
    }

    public override void OnStateExit(Animator animator, AnimatorStateInfo stateInfo, int layerIndex)
    {
        Debug.Log($"EXIT state: {stateInfo.shortNameHash} on {animator.gameObject.name}");
    }
}
```

**What you learn:** These callbacks are “per state”.

---

## 2) Example: `OnStateMachineEnter / OnStateMachineExit`

**Goal:** Print a log when you enter a _sub-state machine_ via Entry, and when you leave via Exit.

### Steps

1. In Animator, create a **Sub-State Machine** called `CombatSM`.
    
2. Inside it, create states (e.g. `Idle`, `Attack`) and connect **Entry → Idle**.
    
3. Create a transition from outside into `CombatSM` (so you flow through Entry).
    
4. Add behaviour to the sub-state machine itself:
    
    - Click the background inside the sub-state machine graph (not a state).
        
    - Inspector → **Add Behaviour** → `LogMachineBehaviour` (below).
        

### Script

```csharp
using UnityEngine;

public class LogMachineBehaviour : StateMachineBehaviour
{
    public override void OnStateMachineEnter(Animator animator, int stateMachinePathHash)
    {
        Debug.Log($"ENTER STATE MACHINE on {animator.gameObject.name}");
    }

    public override void OnStateMachineExit(Animator animator, int stateMachinePathHash)
    {
        Debug.Log($"EXIT STATE MACHINE on {animator.gameObject.name}");
    }
}
```

**What you learn:** This fires when you flow through **Entry/Exit** of that _machine_, not a single state.

---

## 3) Example: Root Motion with `OnAnimatorMove`

**Goal:** Show how Unity gives you root motion each frame, and you can apply/override it.

### Setup

- Your animation clip must have **root motion** (like a walk cycle that actually moves forward).
    
- On Animator component, enable **Apply Root Motion**.
    

### Script (put on the same GameObject as Animator)

```csharp
using UnityEngine;

public class RootMotionExample : MonoBehaviour
{
    Animator anim;

    void Awake() => anim = GetComponent<Animator>();

    void OnAnimatorMove()
    {
        // This is the movement coming from the animation this frame:
        Vector3 delta = anim.deltaPosition;
        Quaternion rot = anim.deltaRotation;

        // Example: apply it manually (instead of Unity doing it automatically)
        transform.position += delta;
        transform.rotation *= rot;

        // Debug.Log($"RootMotion delta: {delta}");
    }
}
```

**What you learn:** `OnAnimatorMove` is your hook to control “movement from animation”.

---

## 4) Example: IK with `OnAnimatorIK`

**Goal:** Make the character’s right hand follow a target object.

### Setup

1. Humanoid rig (important!)
    
2. In Animator → Layer settings: **enable “IK Pass”**
    
3. Create an empty GameObject in scene called `HandTarget` and move it near the hand.
    

### Script

```csharp
using UnityEngine;

public class IKExample : MonoBehaviour
{
    public Transform rightHandTarget;
    Animator anim;

    void Awake() => anim = GetComponent<Animator>();

    void OnAnimatorIK(int layerIndex)
    {
        if (!rightHandTarget) return;

        anim.SetIKPositionWeight(AvatarIKGoal.RightHand, 1f);
        anim.SetIKRotationWeight(AvatarIKGoal.RightHand, 1f);

        anim.SetIKPosition(AvatarIKGoal.RightHand, rightHandTarget.position);
        anim.SetIKRotation(AvatarIKGoal.RightHand, rightHandTarget.rotation);
    }
}
```

**What you learn:** IK runs after animation sampling, so you “adjust” bones at the end.

---

## 5) Example: Animation Event (“Fire Animation Events”)

**Goal:** Trigger a function exactly at a frame in the clip (like footstep sound).

### Steps

1. Open the animation clip in **Animation** window.
    
2. Move timeline to the moment you want (e.g. foot hits ground).
    
3. Click **Add Event**.
    
4. Set function name to `Footstep`.
    

### Script (on the same GameObject that has the Animator)

```csharp
using UnityEngine;

public class AnimationEventExample : MonoBehaviour
{
    // Must match the event function name exactly
    public void Footstep()
    {
        Debug.Log("FOOTSTEP event fired!");
    }
}
```

**What you learn:** Unity calls your method when the timeline passes the event.

---

# Why you might “not see” some callbacks

- `OnAnimatorIK` won’t run unless: **Humanoid + IK Pass enabled**
    
- `OnStateMachineEnter/Exit` won’t run unless transition flows through **Entry/Exit** of that machine
    
- Root motion callbacks are meaningful only if your clip contains root motion / Apply Root Motion is relevant
    



#### Coroutines

A **coroutine** in Unity is basically a “pause-able function.”  
It lets you write time-based or multi-frame logic **without** manually tracking timers in `Update()`.

Think of it like: _“Do step A, wait a bit (or wait for something), then continue with step B later.”_  
Unity runs coroutines on the **main thread**, but they’re scheduled across frames.

---

## The core idea

A coroutine is a method that returns `IEnumerator` and uses `yield return ...` to “pause”.

```csharp
using UnityEngine;
using System.Collections;

public class CoroutineBasics : MonoBehaviour
{
    void Start()
    {
        StartCoroutine(MyCoroutine());
    }

    IEnumerator MyCoroutine()
    {
        Debug.Log("Step 1");
        yield return null;  // wait 1 frame
        Debug.Log("Step 2 (next frame)");
    }
}
```

---

# What those `yield` types mean (with examples)

## 1) `yield return null`

**Meaning:** Resume on the **next frame**, after Unity has finished calling `Update()` on scripts for this frame.

**Use case:** “Wait one frame” (common for letting something initialize, or waiting for Animator/UI to update).

```csharp
IEnumerator WaitOneFrame()
{
    Debug.Log("Now");
    yield return null;
    Debug.Log("Next frame");
}
```

---

## 2) `yield return new WaitForSeconds(seconds)`

**Meaning:** Resume after at least **that many seconds** have passed (scaled by `Time.timeScale`), and it resumes after the frame’s Updates.

**Use case:** Delays, cooldowns, timed sequences.

```csharp
IEnumerator Countdown()
{
    Debug.Log("3...");
    yield return new WaitForSeconds(1f);
    Debug.Log("2...");
    yield return new WaitForSeconds(1f);
    Debug.Log("1...");
    yield return new WaitForSeconds(1f);
    Debug.Log("GO!");
}
```

**Note:** If `Time.timeScale = 0` (paused), `WaitForSeconds` will also “pause”.  
(If you want real-time wait, use `WaitForSecondsRealtime`.)

---

## 3) `yield return new WaitForFixedUpdate()`

**Meaning:** Resume right after Unity finishes the **physics step** (`FixedUpdate`) for that tick.

**Use case:** When you need to sync logic with physics (Rigidbody, forces).

```csharp
IEnumerator PhysicsStepExample(Rigidbody rb)
{
    rb.AddForce(Vector3.up * 5f, ForceMode.Impulse);
    yield return new WaitForFixedUpdate(); // wait until physics updates
    Debug.Log("After a physics step, velocity = " + rb.linearVelocity);
}
```

(Depending on Unity version, `linearVelocity` might be `velocity`.)

---

## 4) `yield return www` (old) / `yield return UnityWebRequest.SendWebRequest()` (new)

Your text mentions `WWW` — that’s the **old API**. Modern Unity uses `UnityWebRequest`.

**Meaning:** Wait until a download/network request completes.

### Modern example (recommended)

```csharp
using UnityEngine;
using UnityEngine.Networking;
using System.Collections;

public class DownloadExample : MonoBehaviour
{
    void Start() => StartCoroutine(DownloadText());

    IEnumerator DownloadText()
    {
        using var req = UnityWebRequest.Get("https://example.com");
        yield return req.SendWebRequest(); // wait until finished

        if (req.result != UnityWebRequest.Result.Success)
            Debug.LogError(req.error);
        else
            Debug.Log(req.downloadHandler.text);
    }
}
```

---

## 5) `yield return StartCoroutine(OtherCoroutine())`

**Meaning:** “Run that other coroutine **and wait until it finishes**, then continue.”

**Use case:** Clean “storyboard” sequences, chaining steps.

```csharp
IEnumerator MainSequence()
{
    Debug.Log("A");
    yield return StartCoroutine(SubSequence());
    Debug.Log("C (after SubSequence finished)");
}

IEnumerator SubSequence()
{
    Debug.Log("B1");
    yield return new WaitForSeconds(1f);
    Debug.Log("B2");
}
```

---

# Why coroutines are useful (real gameplay example)

### Example: Temporary invincibility (“i-frames”) after taking damage

```csharp
public class DamageIFrames : MonoBehaviour
{
    bool invincible;

    public void TakeDamage()
    {
        if (invincible) return;

        Debug.Log("Took damage!");
        StartCoroutine(InvincibilityFrames());
    }

    IEnumerator InvincibilityFrames()
    {
        invincible = true;
        Debug.Log("Invincible ON");
        yield return new WaitForSeconds(1.5f);
        invincible = false;
        Debug.Log("Invincible OFF");
    }
}
```

---

# Common gotchas (so Unity doesn’t troll you)

- Coroutines **don’t run** if the GameObject is disabled (and usually stop if the MonoBehaviour is disabled).
    
- `StopCoroutine(...)` or `StopAllCoroutines()` can cancel them.
    
- They are **not multithreading**. They just spread work across frames.
    

Here’s a detailed English summary of the **“roll a cube (tip over edge)”** method in Unity, with all the key ideas you need.

---

## Rolling a Cube in Unity (Edge-Tipping / Grid Roll) — Full Summary

### What “rolling a cube” means here

This is the puzzle-game style roll: the cube does **not** spin around its center.  
Instead, it **tips over one bottom edge**, rotates **exactly 90 degrees**, and ends up **one cube-length** forward/left/right/back.

So each key press (W/A/S/D) makes the cube:

- move exactly **1 unit** (or `gridSize`)
    
- rotate exactly **90°**
    
- stay aligned to a grid (no drifting)
    

---

## The Core Technique: `RotateAround(pivot, axis, angle)`

Unity provides:

```csharp
transform.RotateAround(pivot, axis, angle);
```

This rotates the object around a **pivot point** and around a **rotation axis** by some angle in degrees.

For a real cube roll:

- **pivot** = the bottom edge the cube is tipping over
    
- **axis** = direction of that edge (line direction)
    
- **angle** = 90 degrees (the cube tips onto the next face)
    

---

## Step 1: Choose a direction (Input)

You pick a direction based on input:

- W → `Vector3.forward`
    
- S → `Vector3.back`
    
- A → `Vector3.left`
    
- D → `Vector3.right`
    

You must also prevent rolling again while already rolling:

- use a boolean `isRolling`
    

This avoids overlapping rotations (which causes messy motion).

---

## Step 2: Compute the Pivot (the edge on the ground)

Assume the cube’s center is at `transform.position`.

If cube size is `gridSize` (often 1):

- from center to bottom face = `down * gridSize/2`
    
- from center to the side you’re rolling toward = `dir * gridSize/2`
    

So pivot is:

```csharp
pivot = transform.position 
      + Vector3.down * (gridSize / 2f)
      + dir * (gridSize / 2f);
```

### Why this is correct

That point is exactly the **bottom edge** in the direction of the roll:

- rolling forward → bottom-front edge
    
- rolling right → bottom-right edge  
    etc.
    

This is why the cube visually “tips” realistically.

---

## Step 3: Compute the Rotation Axis (which way the edge points)

The edge you roll over is perpendicular to `dir` and lies on the ground.

A simple correct axis is:

```csharp
axis = Vector3.Cross(Vector3.up, dir);
```

Examples:

- `dir = forward` → `axis = right` (roll forward rotates around X)
    
- `dir = right` → `axis = back` (roll right rotates around -Z)
    

So `Cross(up, dir)` gives you the edge axis automatically.

---

## Step 4: Animate the roll over time (Coroutine)

Instead of rotating 90° instantly, you animate smoothly using a coroutine:

- total rotation must be **90°**
    
- the roll should take `rollDuration` seconds
    
- each frame rotate a little bit based on `Time.deltaTime`
    

Angle per frame:

```csharp
anglePerFrame = (90f * dt) / rollDuration;
```

Loop:

```csharp
while (elapsed < rollDuration)
{
    transform.RotateAround(pivot, axis, anglePerFrame);
    elapsed += dt;
    yield return null; // wait until next frame
}
```

### Why a coroutine is ideal

It naturally spreads the motion across multiple frames without needing complex timer code in `Update()`.

---

## Step 5: Snap Position & Rotation (important!)

Floating point math causes tiny errors. After many rolls, you can drift off-grid.

So after the roll, you snap:

### Snap position to grid

```csharp
p.x = Mathf.Round(p.x / gridSize) * gridSize;
p.y = Mathf.Round(p.y / gridSize) * gridSize;
p.z = Mathf.Round(p.z / gridSize) * gridSize;
transform.position = p;
```

### Snap rotation to 90° steps

```csharp
e.x = Mathf.Round(e.x / 90f) * 90f;
e.y = Mathf.Round(e.y / 90f) * 90f;
e.z = Mathf.Round(e.z / 90f) * 90f;
transform.eulerAngles = e;
```

This guarantees:

- no gradual drifting
    
- cube always stays perfectly aligned
    
- grid movement remains stable forever
    

---

## The Full Working Script (Reference)

This is the complete common version:

```csharp
using UnityEngine;
using System.Collections;

public class GridCubeRoll : MonoBehaviour
{
    public float rollDuration = 0.15f;
    public float gridSize = 1f;

    bool isRolling;

    void Update()
    {
        if (isRolling) return;

        if (Input.GetKeyDown(KeyCode.W)) StartCoroutine(Roll(Vector3.forward));
        else if (Input.GetKeyDown(KeyCode.S)) StartCoroutine(Roll(Vector3.back));
        else if (Input.GetKeyDown(KeyCode.A)) StartCoroutine(Roll(Vector3.left));
        else if (Input.GetKeyDown(KeyCode.D)) StartCoroutine(Roll(Vector3.right));
    }

    IEnumerator Roll(Vector3 dir)
    {
        isRolling = true;

        Vector3 pivot = transform.position
                      + Vector3.down * (gridSize / 2f)
                      + dir * (gridSize / 2f);

        Vector3 axis = Vector3.Cross(Vector3.up, dir);

        float elapsed = 0f;

        while (elapsed < rollDuration)
        {
            float dt = Time.deltaTime;
            float angle = (90f * dt) / rollDuration;

            transform.RotateAround(pivot, axis, angle);

            elapsed += dt;
            yield return null;
        }

        // Snap to grid
        Vector3 p = transform.position;
        p.x = Mathf.Round(p.x / gridSize) * gridSize;
        p.y = Mathf.Round(p.y / gridSize) * gridSize;
        p.z = Mathf.Round(p.z / gridSize) * gridSize;
        transform.position = p;

        // Snap rotation to 90 degrees
        Vector3 e = transform.eulerAngles;
        e.x = Mathf.Round(e.x / 90f) * 90f;
        e.y = Mathf.Round(e.y / 90f) * 90f;
        e.z = Mathf.Round(e.z / 90f) * 90f;
        transform.eulerAngles = e;

        isRolling = false;
    }
}
```

---

## When this approach is best

Use this when you want:

- deterministic grid movement
    
- a clean puzzle feel
    
- exact steps (no sliding)
    
- controlled animation
    



`Update()` runs **once per rendered frame**, and the number of frames per second can change (30 FPS, 60 FPS, 144 FPS, spikes, etc.).  
`Time.deltaTime` is **the time (in seconds) since the last frame**. Multiplying by it makes motion **frame-rate independent**.

### Why multiply by `Time.deltaTime`?

If you do this in `Update()`:

```csharp
transform.position += Vector3.forward * 5f;
```

That means **“move 5 units per frame.”**  
At 60 FPS → 5 * 60 = **300 units/sec**  
At 30 FPS → 5 * 30 = **150 units/sec**

So the same game runs at different speeds on different machines.

If you do:

```csharp
transform.position += Vector3.forward * 5f * Time.deltaTime;
```

That means **“move 5 units per second”**, regardless of FPS.

Same for rotation:

```csharp
transform.Rotate(0f, 90f * Time.deltaTime, 0f); // 90 degrees per second
```

---

## When you can omit `Time.deltaTime`

You can omit it when the value is **already time-based** or when you want a **per-frame step** on purpose.

### 1) In `FixedUpdate()` with physics, use `Time.fixedDeltaTime` (or sometimes nothing)

`FixedUpdate()` runs on a fixed timestep (default 0.02s), not per rendered frame.

Common physics patterns:

- Use forces without deltaTime (Unity integrates over time internally):
    

```csharp
void FixedUpdate()
{
    rb.AddForce(Vector3.forward * 10f);
}
```

- If you’re manually integrating velocity/position in FixedUpdate, then multiply by `Time.fixedDeltaTime`:
    

```csharp
void FixedUpdate()
{
    rb.MovePosition(rb.position + Vector3.forward * speed * Time.fixedDeltaTime);
}
```

### 2) Discrete “one step” actions (grid/puzzle movement)

If the action is **one event per input**, not continuous motion, you don’t use deltaTime.

Example: move exactly 1 tile when key is pressed:

```csharp
if (Input.GetKeyDown(KeyCode.W))
    transform.position += Vector3.forward; // one grid step
```

### 3) When using interpolation functions that already take deltaTime

Some Unity helpers are written to be used with deltaTime _inside_ the call, but you still usually provide it.

Examples:

- `Quaternion.Slerp(current, target, t)` expects `t` in [0..1], so you often compute `t` using deltaTime:
    

```csharp
transform.rotation = Quaternion.Slerp(transform.rotation, targetRot, turnSpeed * Time.deltaTime);
```

Here you didn’t “omit” deltaTime, you just used it as part of the smoothing factor.

### 4) Coroutines that yield time instructions

Inside coroutines, you often _don’t_ multiply movement by deltaTime **if** you’re stepping by fixed amounts per iteration intentionally.  
But if you’re doing smooth motion over time in a coroutine loop, you still use deltaTime.

---

## A good rule of thumb

- **Continuous motion in `Update()`** → multiply by `Time.deltaTime`.
    
- **Physics in `FixedUpdate()`** → use forces/physics APIs; if doing manual motion, use `Time.fixedDeltaTime`.
    
- **Discrete steps / single actions** (grid move, turn 90°, UI page change) → no deltaTime.
    

The universe hates inconsistent units: if your variable is “units per second” or “degrees per second,” you need deltaTime somewhere in the math so it actually becomes “units this frame.”




# Module 2 – Time & Determinism


### Variable vs. Fixed timesteps

Unity updates game logic in two independent loops:

- **Variable frame loop (`Update`)** – This loop runs once per rendered frame. The time between frames varies depending on device performance and the workload. The manual explains that the frame rate can vary because of device capabilities and the complexity of the current frame. Code placed in `Update()` should scale its operations by the time elapsed since the previous frame, obtained via `Time.deltaTime`. Otherwise, objects will move at inconsistent speeds when the frame rate changes.
    
- **Fixed timestep loop (`FixedUpdate`)** – Unity’s physics system runs at a fixed timestep independent of the frame rate. At the start of each frame, Unity performs as many `FixedUpdate` calls as necessary to catch up with real time. The default timestep is 0.02 seconds (50 updates per second), and you can read or modify it via `Time.fixedDeltaTime` or by editing **Project Settings → Time**. If the frame rate is higher than the fixed timestep, some frames have no `FixedUpdate` call; if the frame rate is lower, multiple `FixedUpdate` calls occur per frame.
    

### `Update`, `FixedUpdate` and `LateUpdate`

- **`Update`** – Called once per frame on enabled scripts. Use it for input handling, non‑physics movement and general game logic. Multiply movement by `Time.deltaTime` to make it frame‑rate independent.
    
- **`FixedUpdate`** – Called at the frequency of the physics system. Use it for applying forces or performing deterministic physics updates. Do not multiply by `Time.deltaTime` here; `Time.fixedDeltaTime` already matches the fixed timestep. Changing the fixed timestep directly influences simulation determinism; more frequent updates yield smoother physics but increase CPU load.
    
- **`LateUpdate`** – Called once per frame **after** all `Update` calls. Use it to order execution; for example, a camera following a moving object should update in `LateUpdate` so the object’s `Update` has already changed its position. It also uses `Time.deltaTime` for time-based operations.



- **`Time.time`**  
    The number of **seconds since you pressed Play** (game start).  
    Useful for “how long has the game been running?” or timers like `if (Time.time > nextSpawnTime)`.
    
- **`Time.deltaTime`**  
    The time (seconds) between **this frame and the last frame**. It changes with FPS.  
    Use it in `Update()` to make movement/rotation **per second**, not per frame.
    
- **`Time.timeScale`**  
    A multiplier for “game time speed.”  
    `1` = normal, `0.5` = slow motion, `0` = pause.  
    Important: many things (like `WaitForSeconds`, `deltaTime`, physics) are affected by this.
    
- **`Time.fixedDeltaTime`**  
    The step size (seconds) for Unity’s **FixedUpdate/physics loop**.  
    Default is usually **0.02** (50 physics ticks per second).  
    Smaller = more accurate physics but more CPU cost.
    
- **`Time.maximumDeltaTime`**  
    A safety cap: the **maximum deltaTime Unity will report** if a frame takes forever (lag spike).  
    Prevents huge jumps (like physics exploding or objects teleporting after a freeze).
    

That’s the “time toolbox”: `time` = total elapsed, `deltaTime` = frame gap, `timeScale` = speed knob, `fixedDeltaTime` = physics tick, `maximumDeltaTime` = lag limiter.


Here’s the **summary** first, then a **detailed, practical example** you can copy into Unity.

---

## Summary (what this page is saying)

A **coroutine** is a method that can **pause (`yield`) and continue later**, so its work can happen across **multiple frames** instead of all in one frame.

- Normal methods run **start → finish in the same frame**.
    
- Coroutines run **step → pause → step → pause**, so you can do things like fades, delays, sequences, waiting for downloads, etc.
    
- Coroutines are **not threads**. They still run on Unity’s **main thread**. If you do heavy CPU work inside a coroutine, you can still freeze the game.
    
- You start them with `StartCoroutine(...)`.
    
- You stop them with `StopCoroutine(...)` or `StopAllCoroutines()`.
    
- They stop automatically if the **GameObject becomes inactive** or the script is **destroyed**.
    
- `yield return` decides **when** it resumes:
    
    - `yield return null` → next frame
        
    - `yield return new WaitForSeconds(t)` → after t seconds (affected by `Time.timeScale`)
        
    - `yield return new WaitForFixedUpdate()` → after physics step
        
    - (network/async ops) yield until done
        

---

## Detailed example: Fade out + cancel + optional fade in

This example fades a cube’s material alpha from 1 → 0 smoothly over time, and shows best practices:

- uses `Time.deltaTime` for smooth timing
    
- supports **canceling** the previous coroutine
    
- works with a Renderer (Cube, Sphere, etc.)
    
- explains the “transparent material” requirement
    

### 1) Script: `Fader.cs`

Attach this to your Cube (or any object with a Renderer).

```csharp
using UnityEngine;
using System.Collections;

public class Fader : MonoBehaviour
{
    [Header("Fade Settings")]
    public float fadeDuration = 1.0f;

    Renderer rend;
    Coroutine runningFade;

    void Awake()
    {
        rend = GetComponent<Renderer>();
    }

    void Update()
    {
        // Press F to fade out
        if (Input.GetKeyDown(KeyCode.F))
        {
            StartFadeTo(0f);
        }

        // Press G to fade in
        if (Input.GetKeyDown(KeyCode.G))
        {
            StartFadeTo(1f);
        }

        // Press X to stop any fade
        if (Input.GetKeyDown(KeyCode.X))
        {
            StopFade();
        }
    }

    public void StartFadeTo(float targetAlpha)
    {
        // If a fade is already running, stop it first
        if (runningFade != null)
            StopCoroutine(runningFade);

        runningFade = StartCoroutine(FadeTo(targetAlpha, fadeDuration));
    }

    public void StopFade()
    {
        if (runningFade != null)
        {
            StopCoroutine(runningFade);
            runningFade = null;
        }
    }

    IEnumerator FadeTo(float targetAlpha, float duration)
    {
        // IMPORTANT: Using .material creates an instance for this renderer,
        // so you don't accidentally change the shared material for all objects.
        Material mat = rend.material;

        Color c = mat.color;
        float startAlpha = c.a;

        float t = 0f;
        while (t < duration)
        {
            t += Time.deltaTime; // time passed since last frame
            float normalized = Mathf.Clamp01(t / duration);

            c.a = Mathf.Lerp(startAlpha, targetAlpha, normalized);
            mat.color = c;

            yield return null; // resume next frame
        }

        // Ensure final alpha is exact
        c.a = targetAlpha;
        mat.color = c;

        runningFade = null;
    }
}
```

### 2) IMPORTANT: Make the material actually support transparency

If your cube doesn’t visually fade, it’s usually because the material is **opaque**.

- **Built-in Render Pipeline (Standard shader):**
    
    - Select the Material → set **Rendering Mode** to **Fade** or **Transparent**
        
- **URP (Universal Render Pipeline / Lit shader):**
    
    - Select the Material → **Surface Type** = **Transparent**
        
    - (Sometimes also enable alpha in Base Map color)
        

Now alpha changes will actually show.

---

## What this example demonstrates (mapped to the doc)

- The coroutine is `IEnumerator FadeTo(...)`.
    
- It pauses each frame at `yield return null`.
    
- Variables like `t`, `c`, `startAlpha` keep their values between frames.
    
- `StartCoroutine` begins it, `StopCoroutine` cancels it.
    
- Using `Time.deltaTime` makes the fade duration consistent regardless of FPS.
    

---

## Variant: “step fade” like the doc (WaitForSeconds)

If you want a fixed “tick” fade (like every 0.1 seconds), use:

```csharp
IEnumerator StepFade()
{
    Material mat = GetComponent<Renderer>().material;
    Color c = mat.color;

    for (float a = 1f; a >= 0f; a -= 0.1f)
    {
        c.a = a;
        mat.color = c;
        yield return new WaitForSeconds(0.1f); // waits real game-time (scaled)
    }
}
```

This looks more “steppy” but it’s simple.

---

If you tell me whether you’re using **Built-in** or **URP**, I can point to the exact transparency setting so your cube definitely fades instead of staying solid.


## 2. Project Setup – Deterministic Mover

This mini project demonstrates how variable and fixed timestep code affects movement and determinism. You will build a **Deterministic Mover** scene with two objects: one moved in `Update` (smooth mode) and the other moved in `FixedUpdate` (fixed tick mode). A UI panel will show frame count, fixed update count and the positions of both objects for comparison.

### Scene preparation

1. **Create scene** – In your existing Unity project, create a new scene called `DeterministicMover.unity` in `Assets/Scenes/` and open it.
    
2. **Add objects** – Add two 3D primitives:
    
    - **SmoothCube** – A Cube positioned at (–3, 0.5, 0). Attach a material for differentiation.
        
    - **FixedCube** – A Cube positioned at (3, 0.5, 0).
        
3. **Create UI** – In the Hierarchy, right‑click and choose `UI → Canvas` (screen space). Under the Canvas, add a `Text` (TextMeshPro) object or UI Text to display counts and positions. Anchor it to the top left and size it appropriately. For TextMeshPro, install TMP essentials if prompted.
    
4. **Create Scripts** – In `Assets/Scripts/`, create `DeterministicMover.cs` and `FixedMover.cs` as below:
```C#
using UnityEngine;
using TMPro;  // remove if using legacy UI Text

public class DeterministicMover : MonoBehaviour
{
    [SerializeField] private float speed = 2f;
    [SerializeField] private TextMeshProUGUI hudText; // assign via Inspector

    private int frameCount;
    private int fixedCount;
    private Vector3 smoothPosition;

    void Start()
    {
        // initialize positions
        smoothPosition = transform.position;
    }

    void Update()
    {
        // frame‑rate dependent movement: move right at speed per second
        float move = speed * Time.deltaTime; // use deltaTime:contentReference[oaicite:32]{index=32}
        smoothPosition.x += move;
        transform.position = smoothPosition;

        frameCount++;
        UpdateHUD();
    }

    public void IncrementFixedCount()
    {
        fixedCount++;
    }

    private void UpdateHUD()
    {
        if (hudText != null)
        {
            hudText.text = $"Frames: {frameCount}\nFixed: {fixedCount}\nSmoothCube X: {smoothPosition.x:F2}";
        }
    }
}

```

This script moves the GameObject smoothly in `Update` using `Time.deltaTime` and updates a UI label with counts and position. It also provides a public method `IncrementFixedCount()` called by the fixed mover to keep track of `FixedUpdate` calls.


```C#
using UnityEngine;

public class FixedMover : MonoBehaviour
{
    [SerializeField] private float speed = 2f;
    [SerializeField] private DeterministicMover monitor; // reference to the smooth mover script

    private Vector3 fixedPosition;

    void Start()
    {
        fixedPosition = transform.position;
    }

    void FixedUpdate()
    {
        // deterministic movement: move right by speed * fixedDeltaTime
        float move = speed * Time.fixedDeltaTime; // fixedDeltaTime gives fixed timestep:contentReference[oaicite:33]{index=33}
        fixedPosition.x += move;
        transform.position = fixedPosition;

        if (monitor != null)
        {
            monitor.IncrementFixedCount();
        }
    }
}

```


his script moves the GameObject deterministically in `FixedUpdate` using `Time.fixedDeltaTime`. It also informs the `DeterministicMover` script each time a fixed update occurs.

5. **Link scripts** – Attach `DeterministicMover` to the `SmoothCube` and assign the `hudText` reference by dragging the text object from the Hierarchy. Attach `FixedMover` to `FixedCube` and set the `monitor` reference to the `SmoothCube` (drag the object onto the field in the Inspector).
    
6. **Adjust Time Settings** – Open **Edit → Project Settings → Time** and note the `Fixed Timestep` value (default 0.02). To see more fixed updates per frame, temporarily set `Application.targetFrameRate` in a script or reduce `Fixed Timestep` (e.g., 0.05). Observe differences in counts.
    

### Running the experiment

- Enter Play mode. Both cubes should move to the right. The UI shows the number of frames, fixed updates and the smooth cube’s X‑position.
    
- At high frame rates, there may be more `Update` calls than `FixedUpdate` calls; the counts will reflect this difference. Lower your frame rate via `QualitySettings.vSyncCount` or `Application.targetFrameRate` (e.g., set to 30) and note how the ratio changes. Regardless of frame rate, the fixed mover’s position changes consistently due to the fixed timestep and use of `fixedDeltaTime`.



# Jobs

Unity’s **C# Job System** is Unity’s built-in way to run your own code across **multiple CPU cores** safely. It’s designed for **lots of similar work** (arrays of data), not “do random Unity stuff on other threads.”

The big mental model:

- **Main thread**: Unity’s normal world (GameObjects, Transforms, Mesh, Renderer, UI, most UnityEngine APIs).
    
- **Jobs (worker threads)**: fast math on **plain data** (usually `NativeArray<T>`).
    
- You **schedule** jobs, Unity runs them on worker threads, then you **Complete()** when you need the results.
    

---

## Why it’s fast (and safe)

### Performance

Jobs avoid the “one CPU core is pegged, others idle” problem. Great for:

- thousands/millions of elements
    
- heavy math (vectors, matrices, noise, crowd simulation)
    
- repeated per-frame processing
    

### Safety

Unity enforces rules:

- Jobs can’t touch **managed objects** (`class`, `string`, `List<>`, `GameObject`, `Transform` etc.)
    
- Jobs must use **thread-safe containers** (mostly `Native*` types)
    
- Dependencies (`JobHandle`) prevent data races (writing while another job reads)
    

Add **Burst** and jobs can become _very_ fast (SIMD, better compilation).

---

## Job types (what they mean)

### `IJob`

One job, single-threaded (but runs off the main thread).

- Use for one “chunk” of work that’s still heavy.
    

### `IJobParallelFor`

Runs the same code for many indices in parallel.

- Use for “do this for every particle/agent/vertex”.
    

### `IJobParallelForTransform`

Parallel over a `TransformAccessArray` (write/read transforms safely in jobs).

- Good when you must update many transforms efficiently.
    

_(In ECS/DOTS you’ll also see `IJobEntity`, etc., but the above are the classic GameObject-friendly ones.)_

---

## Thread-safe types (NativeContainers)

Common ones:

- `NativeArray<T>`: fixed-size array (fastest baseline)
    
- `NativeList<T>`: dynamic list
    
- `NativeHashMap<K,V>` / `NativeParallelHashMap<K,V>`: hashmap
    
- `NativeQueue<T>`, `NativeStream`, etc.
    

Rules:

- Allocate with an allocator: `Allocator.TempJob` (short lived) or `Allocator.Persistent` (keep across frames).
    
- Always **Dispose()** (or you leak memory).
    
- No managed types inside `T` (must be blittable/struct-like).
    

---

## Job dependencies (the “pipeline”)

A `JobHandle` is a promise: “this job will finish later.”

You can chain jobs like this:

```csharp
JobHandle h1 = jobA.Schedule();
JobHandle h2 = jobB.Schedule(h1);   // jobB waits for jobA
JobHandle h3 = jobC.Schedule(h2);   // chain continues
h3.Complete();                      // wait at the end
```

That’s how you avoid race conditions and keep the main thread free.

---

# Powerful Example 1: 100k agents (Boids-ish) with jobs + Burst

This shows:

- `IJobParallelFor` updating velocity + position for many agents
    
- minimal main-thread work
    
- **Burst** enabled for speed
    

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;

public class MassiveAgentsJobExample : MonoBehaviour
{
    public int count = 100000;
    public float dtScale = 1f;

    NativeArray<Vector3> positions;
    NativeArray<Vector3> velocities;

    void Start()
    {
        positions = new NativeArray<Vector3>(count, Allocator.Persistent);
        velocities = new NativeArray<Vector3>(count, Allocator.Persistent);

        for (int i = 0; i < count; i++)
        {
            positions[i] = Random.insideUnitSphere * 50f;
            velocities[i] = Random.onUnitSphere;
        }
    }

    void Update()
    {
        var job = new IntegrateJob
        {
            Positions = positions,
            Velocities = velocities,
            DeltaTime = Time.deltaTime * dtScale,
            Center = Vector3.zero
        };

        // batchSize controls scheduling granularity (tune it!)
        JobHandle handle = job.Schedule(count, batchSize: 256);

        // Do other main-thread work here while job runs...

        handle.Complete(); // only wait when you need results

        // Example: read back a single agent for debug (don’t loop 100k in main thread)
        // Debug.Log(positions[0]);
    }

    void OnDestroy()
    {
        if (positions.IsCreated) positions.Dispose();
        if (velocities.IsCreated) velocities.Dispose();
    }

    [BurstCompile]
    struct IntegrateJob : IJobParallelFor
    {
        public NativeArray<Vector3> Positions;
        public NativeArray<Vector3> Velocities;

        public float DeltaTime;
        public Vector3 Center;

        public void Execute(int i)
        {
            // Simple “orbit-ish” force toward center
            Vector3 pos = Positions[i];
            Vector3 toCenter = (Center - pos);
            Vector3 accel = Vector3.Cross(toCenter, Vector3.up).normalized * 0.5f;

            Vector3 vel = Velocities[i] + accel * DeltaTime;
            pos += vel * DeltaTime;

            Velocities[i] = vel;
            Positions[i] = pos;
        }
    }
}
```

**When this shines:** thousands+ of agents/particles, heavy math, AI steering, procedural movement.

**Where you must be careful:** if you `Complete()` immediately every frame and do nothing else meanwhile, you reduce the benefit. The win is “schedule early, complete late.”

---

# Powerful Example 2: Update many Transforms in parallel (no per-object Update spam)

This uses `IJobParallelForTransform` to update GameObject transforms safely off the main thread.

```csharp
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using UnityEngine;
using UnityEngine.Jobs;

public class ParallelTransformExample : MonoBehaviour
{
    public Transform[] objects;
    TransformAccessArray taa;
    NativeArray<Vector3> velocities;

    void OnEnable()
    {
        taa = new TransformAccessArray(objects);
        velocities = new NativeArray<Vector3>(objects.Length, Allocator.Persistent);

        for (int i = 0; i < velocities.Length; i++)
            velocities[i] = Random.onUnitSphere * 2f;
    }

    void Update()
    {
        var job = new MoveTransformsJob
        {
            Velocities = velocities,
            DeltaTime = Time.deltaTime
        };

        JobHandle h = job.Schedule(taa);
        h.Complete();
    }

    void OnDisable()
    {
        if (taa.isCreated) taa.Dispose();
        if (velocities.IsCreated) velocities.Dispose();
    }

    [BurstCompile]
    struct MoveTransformsJob : IJobParallelForTransform
    {
        [ReadOnly] public NativeArray<Vector3> Velocities;
        public float DeltaTime;

        public void Execute(int index, TransformAccess t)
        {
            t.position += Velocities[index] * DeltaTime;
        }
    }
}
```

**When this shines:** thousands of moving objects, crowd props, bullets, fish, debris — and you don’t want 5000 `Update()` calls.

**When not:** if you only have 10–50 objects, the overhead can be bigger than the gain.

---

## Where you SHOULD use the Job System

Use jobs when you have **large, repetitive, data-parallel work**, like:

- particle/agent simulation
    
- procedural generation (noise, voxel ops, heightmaps)
    
- mass transforms updates
    
- expensive math for animation tools (not Animator callbacks; custom math)
    
- mesh deformation _math_ (compute vertices in a job, apply to mesh on main thread)
    
- broadphase-like computations, spatial hashing (with NativeHashMap)
    

Rule of thumb: if it’s “do the same thing for 10,000+ items,” jobs are a great fit.

---

## Where you should NOT (or usually shouldn’t) use it

Avoid jobs when:

- You need to call UnityEngine APIs (Instantiate, GetComponent, Physics.Raycast, Animator, UI, etc.)
    
- You are dealing with tiny workloads (jobs have scheduling overhead)
    
- The logic is heavily branchy or depends on lots of object graphs
    
- You’re doing blocking I/O (file/network). Use `async/await` for that.
    
- You need immediate results every time and you can’t overlap work (jobs still may help, but less)
    

Also: jobs are **not threads for “anything”**. They’re for structured compute.

---

## Common best practices (the difference between “works” and “fast”)

- **Use Burst** (`[BurstCompile]`) for serious speedups.
    
- **Reuse NativeArrays** (allocate once, keep `Allocator.Persistent`, dispose on destroy).
    
- **Schedule early, complete late** (overlap work).
    
- **Tune batch size** for `IJobParallelFor` (often 64–512 range; profile it).
    
- Avoid `NativeDisableParallelForRestriction` unless you really know why (it can reintroduce race bugs).
    


# Rigidbody


### Mass

How “heavy” the body is (in kg-ish units).

- Higher mass = harder to push/accelerate with the same force.
    
- Gravity acceleration is the same for all masses (ignoring drag), but collisions feel different.
    

### Drag (Linear Drag)

Air resistance for **linear movement** (slows down velocity).

- 0 = no slowdown
    
- Higher = the object “glides less” and stops faster.
    

_(In newer Unity versions this may be called **Linear Damping**.)_

### Angular Drag

Air resistance for **rotation** (slows spinning).

- Higher = stops rotating sooner.
    

_(May be called **Angular Damping** in newer versions.)_

### Automatic Center Of Mass ✅

Unity automatically computes the **center of mass** from colliders.

- If you disable it, you can manually set the center of mass (useful for making objects tip easier / harder).
    

### Automatic Tensor ✅

Unity automatically computes the **inertia tensor** (how hard it is to rotate around each axis).

- Disable only if you know what you’re doing and want custom rotational behavior (e.g., make something resist spinning on one axis).
    

### Use Gravity ✅

If enabled, Unity applies global gravity (`Physics.gravity`) to this Rigidbody.

### Is Kinematic

If enabled, the Rigidbody is **not driven by physics** (gravity/forces/collisions won’t move it).

- You move it by code/animation (`transform`, `MovePosition`, etc.).
    
- It can still affect other dynamic bodies (depending on settings), but it won’t react like a normal physics object.
    

### Interpolate (None / Interpolate / Extrapolate)

Smoothing for rendering between physics steps (physics runs in `FixedUpdate`, rendering in `Update`).

- **None**: raw physics positions → can look jittery if camera follows closely
    
- **Interpolate**: smooths motion (most common choice for player objects)
    
- **Extrapolate**: predicts forward; can look snappy but sometimes overshoots
    

### Collision Detection (Discrete / Continuous…)

How Unity detects collisions for this Rigidbody.

- **Discrete**: cheaper, good for slow/normal objects
    
- **Continuous / Continuous Dynamic**: helps prevent “tunneling” (fast objects passing through colliders)  
    Use continuous modes for bullets, fast-moving small objects, or high-speed characters.
    

### Constraints

Locks movement/rotation axes. Common uses:

- Freeze **Rotation X/Z** for a character so it doesn’t fall over
    
- Freeze **Position Y** for a top-down game object, etc.
    

### Layer Overrides

Per-Rigidbody override of which **layers it can collide/interact with**, instead of relying only on the global Physics Layer Collision Matrix.  
Useful when you want one special object to ignore/collide differently without changing project-wide settings.

If you tell me what your cube is supposed to do (fall like a block? roll like a character? not tip over?), I can recommend the best values (mass/drag/constraints/interpolation) for that behavior.


# Module 3 – Transforms & Coordinate Spaces

## Summary

## The core idea (the one that saves you hours)

A **Transform** is basically a _coordinate space converter_.

- **Local space**: coordinates relative to the object’s parent (or itself if no parent).
    
- **World space**: coordinates relative to the scene origin `(0,0,0)` in world.
    
- A parent-child relationship means:  
    **child local → parent local → … → world**
    

So when you see:

- `transform.position` → **world position**
    
- `transform.localPosition` → **position relative to parent**
    
- `transform.rotation` → **world rotation**
    
- `transform.localRotation` → **rotation relative to parent**
    

### Why this matters

Most bugs in movement/aiming/placement come from mixing spaces:

- adding a _local_ offset to a _world_ position
    
- using a direction in world when the math expects local
    
- rotating something around the wrong pivot because you used the wrong space
    

---

## The 3 “conversion spells” you’ll use constantly

Unity gives you explicit converters:

### 1) Points (positions)

A **point** is affected by **position + rotation + scale**.

- Local → World: `TransformPoint`
    
- World → Local: `InverseTransformPoint`
    

```csharp
Vector3 worldPoint = someTransform.TransformPoint(localPoint);
Vector3 localPoint = someTransform.InverseTransformPoint(worldPoint);
```

### 2) Directions (like “forward”, “up”, velocity directions)

A **direction** is affected by **rotation + scale**, but **not position**.

- Local → World: `TransformDirection`
    
- World → Local: `InverseTransformDirection`
    

```csharp
Vector3 worldDir = someTransform.TransformDirection(localDir);
Vector3 localDir = someTransform.InverseTransformDirection(worldDir);
```

### 3) Vectors (offsets)

Similar to directions. Often you’ll use `TransformVector`.

---

## Example: “Place an object 2 units in front of a moving/rotating player”

### The wrong way (common beginner bug)

```csharp
spawned.position = player.position + new Vector3(0, 0, 2);
```

Why it’s wrong: `(0,0,2)` is in **world space**, so it always means “north in the scene”, not “in front of the player”.

### The right way (local offset → world)

```csharp
Vector3 localOffset = new Vector3(0, 0, 2);
Vector3 spawnWorldPos = player.TransformPoint(localOffset);
spawned.position = spawnWorldPos;
```

### What’s happening

- `localOffset` is defined in **player local space**
    
- `TransformPoint` converts it into **world space**, respecting:
    
    - player position
        
    - player rotation
        
    - player scale (important if scaled!)
        

### The simpler shorthand (same meaning)

```csharp
spawned.position = player.position + player.forward * 2f;
```

This is often fine, but note:

- `player.forward` is a **world-space direction**
    
- It ignores scale in a way that’s usually desirable for “forward placement”
    
- If the parent has weird non-uniform scaling, `TransformPoint` and `forward` can behave differently
    

---

## Space.World vs Space.Self (Unity’s built-in “which space?” switch)

Many APIs let you choose:

```csharp
transform.Translate(Vector3.forward, Space.Self);  // move along its own forward
transform.Translate(Vector3.forward, Space.World); // move along world forward (Z axis)
```

If movement feels “stuck to the compass” instead of the object, you picked the wrong space.

---

## A super common real bug: aiming at a target with a parent transform

Let’s say a turret is a child of a moving vehicle. You want turret yaw/pitch based on target direction.

If you do:

```csharp
Vector3 dirWorld = target.position - turret.position;
```

That direction is world-space. But if you’re driving a local rotation system, you often want it in **turret local space**:

```csharp
Vector3 dirLocal = turret.InverseTransformDirection(target.position - turret.position);
// now dirLocal.x/y/z tell you where the target is relative to turret's axes
```

That’s the kind of conversion that makes the math suddenly “click”.
![[Pasted image 20260126185834.png]]
![[Pasted image 20260126185842.png]]
![[Pasted image 20260126185850.png]]
![[Pasted image 20260126185904.png]]
![[Pasted image 20260126185920.png]]
![[Pasted image 20260126185935.png]]

---

## Cheat sheet (tattoo-worthy)

- Use **`TransformPoint`** when you mean a **position**
    
- Use **`TransformDirection`** when you mean a **direction**
    
- Use **`InverseTransform…`** when going **world → local**
    
- When something rotates around the wrong thing: you’re mixing spaces or pivot assumptions
    

Alright, turret-on-a-moving-vehicle aiming is the perfect place where coordinate spaces stop being “vibes” and start being linear algebra with a mustache.

You have:

- **Base/Vehicle** transform `B` (moving + rotating in world)
    
- **Turret** transform `T` (child of base; typically yaw-only joint)
    
- **Barrel** transform `P` (child of turret; pitch-only joint)
    
- **Target** world position `Xw`
    

Goal: compute yaw (around turret up axis) and pitch (around barrel right axis) that points the barrel at the target, **even though everything is parented**.

---

## 1) Spaces and the math Unity is doing under the hood

A transform is a matrix:

![[Pasted image 20260125161535.png]]

---

## 2) Why parent transforms make people cry

If you compute direction in world:

![[Pasted image 20260125161550.png]]

So if `d_T = (x, y, z)`, then yaw and pitch become simple trig.

---

## 3) Deriving yaw and pitch from local direction (the clean math)

Let:

![[Pasted image 20260125161614.png]]
---

## 4) Implementation pattern that respects parenting (yaw joint + pitch joint)

Assume:

- `turretYaw` rotates around its **local Y**
    
- `barrelPitch` rotates around its **local X**
    
- Both are children in the hierarchy (turretYaw under base, barrelPitch under turretYaw)
    

```csharp
using UnityEngine;

public class TurretAim : MonoBehaviour
{
    [SerializeField] Transform turretYaw;    // yaw joint (child of base)
    [SerializeField] Transform barrelPitch;  // pitch joint (child of turretYaw)
    [SerializeField] Transform target;

    void LateUpdate()
    {
        // 1) Direction to target in WORLD
        Vector3 dWorld = target.position - barrelPitch.position;

        // 2) Convert that direction into TURRET LOCAL space
        // Use turretYaw because yaw happens in that space.
        Vector3 dLocal = turretYaw.InverseTransformDirection(dWorld);

        // 3) Yaw from local x,z
        float yawRad = Mathf.Atan2(dLocal.x, dLocal.z);
        float yawDeg = yawRad * Mathf.Rad2Deg;

        // 4) Pitch from local y and horizontal distance
        float h = Mathf.Sqrt(dLocal.x * dLocal.x + dLocal.z * dLocal.z);
        float pitchRad = Mathf.Atan2(dLocal.y, h);
        float pitchDeg = pitchRad * Mathf.Rad2Deg;

        // 5) Apply rotations as LOCAL (because rig expects joint angles)
        turretYaw.localRotation = Quaternion.Euler(0f, yawDeg, 0f);
        barrelPitch.localRotation = Quaternion.Euler(-pitchDeg, 0f, 0f);
        // (note the minus: common depending on barrel orientation)
    }
}
```

### Why `barrelPitch.position` for dWorld?

You want the aim direction from the muzzle/joint location, not from turret base pivot, or you’ll get parallax errors (especially at close range).

### Why convert with `turretYaw.InverseTransformDirection`?

Because yaw/pitch trig is easiest when the direction is expressed in the coordinate system whose axes match your joints.

---

## 5) What if you don’t split yaw and pitch joints?

If your turret is just one transform and can rotate freely (like a spaceship gun that can roll), you can just compute a world rotation:

[  
q = \text{LookRotation}(d_W, up)  
]

and set `turret.rotation = q`. Parenting is still fine because `.rotation` is world.

But for realistic rigs, you _want_ decoupled yaw and pitch, so you _must_ do the local-angle math.

---

## 6) The nasty corner cases (a.k.a. “math doesn’t care about your art pipeline”)

### A) Non-uniform scale in the parent chain

If base has scale like (2,1,1) and rotations, direction transforms stop being “pure rotation”. Your (RS) is no longer orthonormal. That can warp aiming.

Practical advice: avoid non-uniform scaling above joints. If you can’t, consider:

- using `InverseTransformPoint` with two points to derive direction:
    
    - `localTarget = turretYaw.InverseTransformPoint(target.position)`
        
    - direction = `localTarget - turretYaw.InverseTransformPoint(barrelPitch.position)` (or turret pivot)  
        This accounts for scale consistently.
        

### B) Turret’s “forward” isn’t +Z

Many models face +X or -Z. Then your trig uses the wrong axes. Fix by:

- reorienting the model (best), or
    
- swapping/sign-flipping the components in the atan2 formulas.
    

### C) Clamping

If barrel can only pitch between limits:

```csharp
pitchDeg = Mathf.Clamp(pitchDeg, minPitch, maxPitch);
```

---

## 7) Intuition check (sanity)

After `dLocal` conversion:

- If target is directly in front: `dLocal ≈ (0, 0, +something)`
    
    - yaw = atan2(0, +) = 0°
        
    - pitch = atan2(0, h) = 0°
        
- If target is to the right: `x>0`, `z>0`
    
    - yaw positive (turn right)
        
- If target is above: `y>0`
    
    - pitch positive (then you might negate when applying depending on your rig)



## Rotation reality check: Euler vs Quaternion

The Inspector shows rotation as `(x, y, z)` degrees (Euler angles) because humans like that. Unity stores rotation as a **Quaternion** because computers like that (no gimbal lock, smooth interpolation).

- Setting `transform.eulerAngles` is fine for simple stuff.
    
- For aiming/turning smoothly, use `Quaternion` operations:
    
    - `Quaternion.LookRotation`
        
    - `Quaternion.RotateTowards`
        
    - `Quaternion.Slerp`
        

---

## Scale: the silent troublemaker

Scale works “as expected” only when it’s **uniform** (x=y=z). Non-uniform scale can cause:

- colliders behaving oddly (spheres/capsules stay “round-ish”)
    
- child transforms appearing skewed when rotated (shear-like artifacts)
    
- aiming/movement math acting weird because your axes are no longer “clean”
    

Rule of thumb: **avoid non-uniform scaling on parents**, especially for rigs/joints/weapons/turrets.



# Quaternions and Euler Angles

### Unity’s coordinate system (why “left-handed” matters)

Unity’s world axes are:

- **+X** right
    
- **+Y** up
    
- **+Z** forward
    

That “+Z forward” is the classic Unity signature and is part of why people call it **left-handed**. In practice: most Unity rotation APIs behave consistently, so you rarely need to “correct for handedness” unless you’re importing/exporting rotations to other engines/DCC tools or doing custom math with cross products and assumptions from right-handed systems.

---

## Euler angles: three angles, three axis-rotations

When you see `Transform.eulerAngles` (x, y, z), those aren’t a normal vector. They mean:

- rotate about **X** by x degrees
    
- rotate about **Y** by y degrees
    
- rotate about **Z** by z degrees
    

…but **order matters**. Rotations do **not** commute.

![[Pasted image 20260125164706.png]]

and the mapping from angles → orientation becomes non-unique (multiple angle triples describe the same orientation). That’s gimbal lock: not “Unity bug”, but “Euler parameterization has a singularity”.

### Euler angles in Unity: the sneaky practical pitfalls

- `transform.eulerAngles` is **a computed representation**, not a stable stored value.
    
- Unity may return angles wrapped to **0..360**, and it may choose different equivalent triples over time.
    
- Doing “read euler → add 1° → write euler” every frame can introduce jumps, axis coupling, and weird flips.
    

Euler angles are great for:

- Inspector editing
    
- Simple single-axis rotations
    
- UI sliders
    
- Storing your own **yaw/pitch** floats (you control the meaning)
    

---

## Quaternions: axis-angle encoded without singularities

![[Pasted image 20260125164741.png]]
then the rotation (q_A) happens **first**, then (q_B). (Rightmost applied first—same reason as matrices.)

In Unity terms, a common pattern:

```csharp
transform.rotation = Quaternion.AngleAxis(deltaYaw, Vector3.up) * transform.rotation;
```

This means “apply a world-space yaw delta on top of the current rotation”.

If you swap the order, you change the space you rotate in (world vs local feeling).

---

## Converting between them (what Unity provides)

- Euler → Quaternion: `Quaternion.Euler(x, y, z)`
    
- Quaternion → Euler: `q.eulerAngles`
    

These are fine for display/editing, but avoid converting back and forth every frame for control logic unless you really mean it.

---

## Practical “how to use them without pain”

### 1) Smoothly rotate toward a target (use quaternions)

```csharp
Vector3 dir = (target.position - transform.position).normalized;
Quaternion targetRot = Quaternion.LookRotation(dir, Vector3.up);
transform.rotation = Quaternion.RotateTowards(transform.rotation, targetRot, turnSpeedDegPerSec * Time.deltaTime);
```

Why this is good:

- No Euler math
    
- No gimbal lock
    
- Interpolates along the shortest valid rotation
    

### 2) Turret with yaw + pitch joints (Euler is okay _if you control it_)

For a parented turret rig, compute yaw/pitch from a local direction (the clean trig approach), then apply as quaternions:

```csharp
Vector3 dWorld = target.position - barrel.position;
Vector3 dLocal = turretYaw.InverseTransformDirection(dWorld);

float yaw = Mathf.Atan2(dLocal.x, dLocal.z) * Mathf.Rad2Deg;
float h   = Mathf.Sqrt(dLocal.x*dLocal.x + dLocal.z*dLocal.z);
float pitch = Mathf.Atan2(dLocal.y, h) * Mathf.Rad2Deg;

turretYaw.localRotation   = Quaternion.Euler(0f, yaw, 0f);
barrelPitch.localRotation = Quaternion.Euler(-pitch, 0f, 0f);
```

This uses “Euler angles” only as **human-readable joint angles** you control, while still _storing/using_ rotations as quaternions (because `Quaternion.Euler` produces a quaternion).

### 3) If you must clamp angles, store your own angles

Don’t clamp `transform.eulerAngles.x` directly (it wraps and lies). Instead:

- keep `float yaw, pitch;`
    
- update them
    
- clamp them
    
- build rotation from them with `Quaternion.Euler`
    

That avoids the “360° wrap → clamp explodes” problem.

---

## Quick rulebook (keeps projects sane)

- Use **quaternions** for: smooth turning, aiming, camera rigs, interpolation, accumulating rotation, physics-ish behavior.
    
- Use **Euler angles** for: UI/Inspector editing, _controlled_ yaw/pitch roll values you store yourself, simple single-axis rotation.
    
- Avoid repeatedly doing: `transform.eulerAngles = transform.eulerAngles + ...` (it’s a chaos portal).
    

If you want, the next rabbit hole is **local vs world quaternion deltas** (why `delta * rotation` feels different than `rotation * delta`) and how that connects to parent transforms and joint rigs. That’s where the “I can rotate anything anywhere” power unlocks.


Raycasts and LayerMasks are Unity’s way of letting your turret “sense” the world without telepathy.

## Raycast: a laser line query

A **raycast** shoots an invisible line (a “ray”) from an origin in a direction, and asks physics:

> “What collider do I hit first?”

It returns info like:

- which object you hit (`hit.collider`, `hit.transform`)
    
- where you hit (`hit.point`)
    
- the surface normal (`hit.normal`)
    
- how far (`hit.distance`)
    

### Basic raycast for a turret shot (hitscan)

```csharp
Ray ray = new Ray(muzzle.position, muzzle.forward);

if (Physics.Raycast(ray, out RaycastHit hit, 100f))
{
    Debug.Log("Hit: " + hit.collider.name + " at " + hit.point);
}
```

### Why it’s useful in your turret game

- bullets that instantly hit (hitscan)
    
- line-of-sight checks (“can I see the target?”)
    
- ground detection, wall detection, aiming aids
    

---

## LayerMask: “only hit these kinds of objects”

A **LayerMask** is a filter. Without it, raycasts hit _everything_ with a collider, which becomes messy.

Example: you want the turret raycast to hit:

- enemies
    
- environment  
    …but NOT:
    
- the turret’s own colliders
    
- triggers
    
- UI helper colliders
    

### Raycast with LayerMask

```csharp
public LayerMask hitMask;

if (Physics.Raycast(muzzle.position, muzzle.forward, out RaycastHit hit, 100f, hitMask))
{
    // Only colliders on layers included in hitMask can be hit
}
```

### What `LayerMask` actually is

Under the hood it’s a bitmask integer. Each Unity layer is a bit. “Included layers” = bits set to 1.

You almost never need to manually do bit math; Unity’s Inspector lets you pick layers by checkbox.

---

# How to add LayerMasks + Raycasts to your turret project

## Step 1: Create layers

1. In Unity: **Edit → Project Settings → Tags and Layers**
    
2. Under **Layers**, add:
    
    - `Enemy`
        
    - `Environment`
        
    - (optional) `Turret` (so you can ignore yourself)
        

## Step 2: Assign layers to objects

- Select your enemy objects → set **Layer = Enemy**
    
- Select walls/ground → set **Layer = Environment**
    
- Select your turret root and its colliders → set **Layer = Turret** (optional but helpful)
    

## Step 3: Add colliders (raycasts only hit colliders)

Raycasts interact with Unity’s **Physics** system, so targets must have colliders:

- Enemies: `CapsuleCollider` or `BoxCollider`
    
- Environment: `MeshCollider` (static) or primitive colliders
    

If an object has **no collider**, raycast won’t hit it.

## Step 4: Use LayerMasks in scripts

### A) Hitscan shooting mask

Make your turret hit only Enemy + Environment:

```csharp
using UnityEngine;

public class TurretShooter : MonoBehaviour
{
    public Transform muzzle;
    public float range = 100f;
    public LayerMask hitMask;

    void Update()
    {
        if (!Input.GetMouseButtonDown(0)) return;

        if (Physics.Raycast(muzzle.position, muzzle.forward, out RaycastHit hit, range, hitMask))
        {
            Debug.Log("Hit " + hit.collider.name);

            Health hp = hit.collider.GetComponent<Health>();
            if (hp) hp.TakeDamage(10f);
        }
    }
}
```

In the Inspector for `hitMask`, tick:

- ✅ Enemy
    
- ✅ Environment
    
- ❌ Turret (so it doesn’t shoot itself)
    

### B) Line of sight check (don’t shoot through walls)

```csharp
public LayerMask losMask; // usually Enemy + Environment

bool HasLineOfSight(Transform target)
{
    Vector3 toTarget = target.position - muzzle.position;
    float dist = toTarget.magnitude;

    if (Physics.Raycast(muzzle.position, toTarget.normalized, out RaycastHit hit, dist, losMask))
    {
        // if first thing hit is the target -> clear line of sight
        return hit.transform == target || hit.transform.IsChildOf(target);
    }
    return false;
}
```

In the Inspector:

- `losMask` should include Enemy + Environment
    
- (or just Environment if you do a second check)
    

---

## Common “why isn’t my raycast working?” checklist

- The thing you want to hit has a **Collider**?
    
- The ray is pointing where you think? (`Debug.DrawRay`)
    
- Your `LayerMask` includes the target’s layer?
    
- Your object is not on **Ignore Raycast** layer by accident?
    
- You’re in 3D physics: `Physics.Raycast` (not `Physics2D.Raycast`)
    

Debug visual:

```csharp
Debug.DrawRay(muzzle.position, muzzle.forward * range, Color.red);
```

---

## Extra nerdy tip: ignoring triggers

Raycasts can hit triggers unless you tell them not to. You can control that globally or per raycast using `QueryTriggerInteraction`.

```csharp
Physics.Raycast(muzzle.position, muzzle.forward, out RaycastHit hit, range, hitMask, QueryTriggerInteraction.Ignore);
```

---

Next logical upgrade for your turret game: use a **scanner** (OverlapSphere with a LayerMask) to pick targets, then a **raycast LOS** to confirm visibility, then fire. That gives you a turret that behaves like it has a tiny brain instead of omniscient vibes.


# Turret Game – Project Document
**Date:** 26 January 2026  
**Scope:** Prototype in Unity for turret aiming, target selection, and projectile system

---

## 1) Project Summary
This project is a prototype that aims to make a turret rotate toward targets in the scene, select a target, and fire projectiles. During development, the following topics were implemented and practiced: Unity Transform system, coordinate spaces (world/local), Euler and Quaternion rotations, raycast and LayerMask usage, projectile lifecycle, and collision detection.

---

## 2) Scene Setup and Hierarchy
**Recommended pivot hierarchy:**
- TurretRoot  
  - YawPivot *(yaw only – local Y axis)*  
    - PitchPivot *(pitch only – local X axis)*  
      - Muzzle *(spawn point, projectile forward direction)*  

**Note:** If the model’s forward axis (blue arrow = local Z) is incorrect, it is better to rotate the model mesh (child) rather than rotating the pivot.

---

## 3) Core Concepts Learned

### 3.1 Transform and Coordinate Spaces
A Transform represents position (Position), orientation (Rotation), scale (Scale), and the parent-child relationship.
- **World space:** relative to the scene origin  
- **Local space:** relative to the parent  
- **Conversions:**  
  - `TransformPoint` / `InverseTransformPoint` *(points)*  
  - `TransformDirection` / `InverseTransformDirection` *(directions)*  

Child objects are affected by the parent’s transforms. Using the correct space is critical for tasks like aiming.

### 3.2 Euler and Quaternion
- Unity displays **Euler angles** in the Inspector, but stores rotations internally as **Quaternions**.
- When using Euler angles for calculations, issues such as **gimbal lock** and **angle wrapping (0–360)** can appear.

**Practical approach:** store control angles like yaw/pitch as floats (your own values) and apply them using `Quaternion.Euler`. This makes clamping and smoothing safer and more stable.

### 3.3 Raycast and LayerMask
- **Raycast** is a physics query that hits colliders through the physics engine.
- **LayerMask** filters which layers the raycast can hit.

Common error: if `LayerMask` is **0** (not selected in the Inspector), raycasts always return **false**. Also, do not confuse **Collider Layer Overrides** with the GameObject’s **Layer** field.

---

## 4) Implemented Systems

### 4.1 Target Selection
- Simple target selection: random or nearest target from `TargetGenerator.All`.
- Improvement idea: use `OverlapSphere` + `LayerMask` to find targets within range and score them by angle/distance.

### 4.2 Aiming With Yaw/Pitch (Math)
The target direction vector is computed in **world space**, then converted into the correct **local space**. Because yaw and pitch are solved on separate pivots, different spaces are used:

- **Yaw:** `atan2(x, z)` in the yaw pivot’s **parent space**
- **Pitch:** `atan2(y, sqrt(x^2+z^2))` in the **yaw space**, with min/max clamp

**Important detail:** for pitch calculations, using the direction vector from the **PitchPivot position** instead of the muzzle reduces “not aiming exactly” issues caused by pivot–muzzle offsets.

### 4.3 Smoothing
- `Mathf.SmoothDampAngle` was used to smooth angles and reduce jitter and sudden jumps.

Critical lesson: if you compute smoothed values (`yawAngle/pitchAngle`) but apply the *desired* angles instead, smoothing has no effect.

### 4.4 Projectile Spawn and Lifecycle
- Spawn position: `muzzle.position + muzzle.forward * offset` (or `TransformPoint(0,0,offset)`).
- Spawn rotation: typically `muzzle.rotation`.
- Lifetime: `Destroy(projectile, 2f)` to delete after 2 seconds.
- Improvement idea: object pooling for large numbers of projectiles.

### 4.5 Collision Detection
- Physical collisions: `OnCollisionEnter` *(requires Collider + at least one Rigidbody)*.
- Trigger-based hitboxes: `OnTriggerEnter`.
- For fast projectiles: recommend Rigidbody **Collision Detection = Continuous Dynamic**.

### 4.6 Integration With a Domain Model
If the `Target` class is not a MonoBehaviour, it cannot be accessed directly via raycast/collision. Two approaches were discussed:
- **Proxy/Adapter MonoBehaviour:** add a small `TargetProxy` component to the Unity object and delegate to the domain object.
- **Registry/Dictionary:** map `Collider -> DomainTarget`.

---

## 5) Experiments, Issues, and Fixes
- Pitch axis incorrect/mixed: model forward axis and pivot axes were checked; fixed by rotating the mesh child if needed.
- Yaw-space calculation error: converting direction using the wrong transform caused yaw/pitch drift; yaw was solved in the yaw pivot’s parent space.
- Smoothing not applied: smoothed output was computed but desired angles were applied; fixed.
- Raycast returning false: `LayerMask = 0`, wrong target layer selection, missing colliders, or wrong direction; diagnosed using `Debug.DrawRay`.
- Ballistics (lead) failure: fixed division by `2a` in the quadratic solver and ensured the intercept point is actually used for aiming.
- Offset-based inaccuracy: computing direction from the muzzle increased pitch error; using PitchPivot position fixed it.

---

## 6) Debugging and Visualization
- Used `Debug.DrawRay` / `Debug.DrawLine` to visualize ray direction and hit points in the Scene view.
- Used `OnDrawGizmos` to continuously visualize `muzzle.forward`.
- **Magenta line:** intercept (lead) point  
- **Cyan line:** actual target position

---

## 7) Next Improvements
- Target prioritization: combine nearest distance + smallest angle (closest to forward).
- Line-of-sight: raycast against Environment layer to ignore targets behind walls.
- Damage system: multipliers for hitboxes (e.g., headshot), with damage rules in the domain model.
- Ballistics with gravity: parabolic trajectory solution for gravity-enabled projectiles.
- Performance: object pooling, target list update frequency, disabling debug drawings in release.

---

This document summarizes the key concepts learned and approaches tested during the prototype development process.



# Input System

## The core idea (why Actions exist)

Without Actions, you read **device controls directly** in code:

```csharp
moveVector = Gamepad.current.rightStick.ReadValue<Vector2>();
```

That couples your _game meaning_ (“move”) to a _specific device_ (“rightStick on gamepad”). It breaks flexibility:

- adding keyboard means more code branches
    
- remapping controls becomes painful
    
- supporting multiple players gets messy
    

With **Actions**, code talks to _intent_:

```csharp
Vector2 move = moveAction.ReadValue<Vector2>();
```

…and the mapping to devices lives in **bindings** (editable in an asset/inspector, and changeable at runtime).

---

## The 3 main building blocks

### 1) `InputActionAsset`

A container (asset file) for:

- one or more **Action Maps**
    
- optional **Control Schemes** (like “Keyboard&Mouse”, “Gamepad”)
    

Think: “Input database for the whole game.”

### 2) `InputActionMap`

A named group of actions, typically by game state:

- `Gameplay` (move, look, jump)
    
- `UI` (navigate, submit, cancel)
    
- `Menu` (pause, select)
    

Key win: you can enable/disable a whole mode cleanly.

### 3) `InputAction`

A single _meaningful_ input, like:

- `Move` (Vector2)
    
- `Look` (Vector2)
    
- `Jump` (Button)
    
- `Fire` (Button)
    

Actions have:

- **bindings** (what controls trigger it)
    
- optional **interactions** (tap/hold/etc.)
    
- callbacks (`started`, `performed`, `canceled`)
    
- value reading (`ReadValue<T>()`)
    

---

## Bindings: “what controls drive this Action”

A binding points to a control path like:

- `<Gamepad>/leftStick`
    
- `<Keyboard>/space`
    
- `<Mouse>/delta`
    

### Composite bindings (WASD → Vector2)

Instead of manually building a vector from keys, you do:

```csharp
moveAction.AddCompositeBinding("Dpad")
    .With("Up", "<Keyboard>/w")
    .With("Down", "<Keyboard>/s")
    .With("Left", "<Keyboard>/a")
    .With("Right", "<Keyboard>/d");
```

Now `ReadValue<Vector2>()` “just works”.

---

## Enabling/Disabling (the #1 gotcha)

Actions do nothing until enabled.

Common pattern:

```csharp
public InputAction move;
public InputAction jump;

void OnEnable()
{
    move.Enable();
    jump.Enable();
    jump.performed += OnJump;
}

void OnDisable()
{
    jump.performed -= OnJump;
    move.Disable();
    jump.Disable();
}

void OnJump(InputAction.CallbackContext ctx)
{
    // jump!
}
```

If you use an **Action Map**, you can enable the whole map:

```csharp
gameplayMap.Enable();
gameplayMap.Disable();
```

---

## How Actions “fire”: phases + callbacks

Actions move through phases:

- **Waiting** (enabled, listening)
    
- **Started** (input began an interaction)
    
- **Performed** (interaction completed)
    
- **Canceled** (interaction aborted)
    

Example: a **Hold** interaction for charging:

```csharp
var charge = new InputAction(
    type: InputActionType.Button,
    binding: "<Gamepad>/rightTrigger",
    interactions: "hold(duration=0.5)");

charge.started   += _ => Debug.Log("charging...");
charge.performed += _ => Debug.Log("charged! fire!");
charge.canceled  += _ => Debug.Log("canceled");
charge.Enable();
```

---

## Action Types (Value vs Button vs Pass-Through)

### Value (default)

Best for continuous stuff (sticks, mouse delta, triggers-as-float).  
It also does **conflict resolution**: if multiple controls are bound, it picks the most “actuated” control to drive the action.

### Button

For presses. Similar to Value but tuned for buttons and avoids some “initial state” surprises.

### Pass-Through

No conflict resolution: **every bound control can trigger** and you’ll see all of them.  
Great for:

- UI pointer position from mouse + touch
    
- listening to multiple devices simultaneously
    
- multi-bind scenarios where you truly want all sources
    

---

## Two clean ways to consume Actions

### A) Polling (great for movement)

```csharp
void Update()
{
    Vector2 move = moveAction.ReadValue<Vector2>();
    transform.Translate(move * speed * Time.deltaTime);
}
```

### B) Event callbacks (great for “one-shot” actions)

```csharp
jumpAction.performed += ctx => Jump();
```

Use polling for continuous values, callbacks for discrete events. (You _can_ mix.)

---

## PlayerInput (high-level convenience)

`PlayerInput` can:

- auto-enable maps
    
- route events to methods (“Send Messages”, “Unity Events”, or C# events)
    
- manage control schemes
    
- help with local multiplayer (especially with PlayerInputManager)
    

If you’re making a typical character controller, **PlayerInput + Action Asset** is the usual “Unity-approved” path.

---

## Runtime rebinding (the “players can remap controls” feature)

Conceptually:

1. pick an action + binding index
    
2. start an interactive rebind
    
3. save the overrides
    

Sketch:

```csharp
moveAction.PerformInteractiveRebinding(bindingIndex)
    .OnComplete(op =>
    {
        op.Dispose();
        // save moveAction.bindings overrides somewhere
    })
    .Start();
```

(You’ll typically store overrides as JSON and load them next launch.)

---

## Debugging superpowers

- **Input Debugger**: see devices + controls + enabled actions
    
- **InputActionTrace / InputActionVisualizer**: log what triggered what and when
    

When input “does nothing,” it’s almost always:

- action not enabled
    
- wrong map enabled
    
- binding points to wrong control path
    
- control scheme filtering out the device



## Colliders: the core idea

A **Collider** is the invisible “touchable shape” used by Unity’s physics engine. It usually **should not** be the same as your rendered mesh/sprite outline. The trick is: **gameplay needs believable collisions, not perfect geometry**.

A nice mental parallel to Actions:

- **Mesh/Sprite** = how it _looks_
    
- **Collider** = how it _behaves physically_
    

---

## Collider types (and when to use them)

### 1) Primitive colliders (fastest)

**3D:** Box / Sphere / Capsule  
**2D:** BoxCollider2D / CircleCollider2D

Use these for almost everything that moves. They’re cheap and stable.

**Example:** a character often uses a **Capsule** even if the model is detailed—because it slides nicely and doesn’t snag on corners.

### 2) Compound colliders (still fast, more accurate)

Multiple primitives combined to approximate a complex shape.

**Rule of thumb:**  
✅ Multiple colliders are fine.  
✅ Put **one Rigidbody on the root object** (parent), colliders can be on children.

**Example:** a car: one box for body + 4 capsules for wheels (or simplified wheel boxes).

### 3) MeshCollider (3D) / PolygonCollider2D (2D) (expensive)

Use these when primitives can’t approximate well.

**3D MeshCollider:**

- Great for **static level geometry** (rocks, caves, complex terrain chunks).
    
- Bad for moving objects (expensive + can be weird).
    
- **Convex** MeshCollider can collide with other mesh colliders and can be used on some moving objects, but it’s still heavier and has limits.
    

**2D PolygonCollider2D:**

- Good for irregular sprites, but keep vertex count reasonable.
    

---

## Static vs Rigidbody vs Kinematic (the “behavior modes”)

### Static Collider (Collider, no Rigidbody)

- Doesn’t move.
    
- Great for floors/walls.
    
- **Don’t move/scale/enable-disable** these at runtime if you care about performance and correctness.
    

### Rigidbody Collider (Collider + Rigidbody, IsKinematic OFF)

- Fully simulated: forces, gravity, bounces, friction.
    
- **OnCollisionEnter** works here.
    

### Kinematic Rigidbody Collider (Collider + Rigidbody, IsKinematic ON)

- You move it via script (usually Rigidbody.MovePosition / MoveRotation).
    
- It **doesn’t** get pushed by physics, but it **does** push others.
    
- Great for doors, moving platforms, traps.
    

**Cheat-sheet:**

- Never moves → **Static**
    
- Moves due to physics → **Rigidbody (dynamic)**
    
- Moves because _you_ animate/script it but should still collide → **Kinematic**
    

---

## Triggers vs “solid” collisions

### Solid collision

Colliders block each other.

Events:

- `OnCollisionEnter`, `OnCollisionStay`, `OnCollisionExit`
    
- 2D versions: `OnCollisionEnter2D`, etc.
    

**Important gotcha:** for `OnCollision...` to fire, **at least one object must have a Rigidbody that is NOT kinematic** (dynamic Rigidbody). If both are kinematic, you usually won’t get collision callbacks.

### Trigger

Collider is set **Is Trigger** → it does not block, it just detects overlap.

Events:

- `OnTriggerEnter`, `OnTriggerStay`, `OnTriggerExit`
    
- 2D versions: `OnTriggerEnter2D`, etc.
    

**Important gotcha:** trigger events require **at least one Rigidbody (kinematic is fine)** somewhere in the overlap pair, otherwise Unity often won’t send trigger callbacks.

---

## Physics Materials (friction + bounciness)

Attach a **Physic Material** (3D) or **Physics Material 2D** (2D) to colliders to control:

- **Friction** (ice vs rubber)
    
- **Bounciness** (dead thud vs superball)
    

Typical combos:

- Ice: low friction, low bounce
    
- Rubber: higher friction, high bounce
    

This is where “feel” lives—expect trial and error.

---

## Examples (common patterns)

### 1) Coin pickup (Trigger)

- Coin has `Collider (IsTrigger = true)`
    
- Player has `Rigidbody` + `Collider`
    

```csharp
void OnTriggerEnter(Collider other)
{
    if (other.CompareTag("Player"))
    {
        // add score, play sound, destroy coin
        Destroy(gameObject);
    }
}
```

(2D: `OnTriggerEnter2D(Collider2D other)`)

### 2) Bullet hits enemy (Solid collision)

- Bullet has Rigidbody (usually dynamic) + collider
    
- Enemy has collider (maybe Rigidbody too)
    

```csharp
void OnCollisionEnter(Collision collision)
{
    if (collision.collider.CompareTag("Enemy"))
    {
        // deal damage, spawn effects
    }
}
```

### 3) Sliding door (Kinematic)

- Door: Rigidbody (IsKinematic ON) + collider
    
- When opening, move via physics-friendly methods (preferred over raw Transform for consistent physics)
    

---

## What you should learn (the “you truly get it” checklist)

1. Pick the right collider type (primitive vs compound vs mesh/polygon) based on **movement + performance**
    
2. Correctly choose **Static vs Dynamic Rigidbody vs Kinematic**
    
3. Know when to use **Trigger** vs solid collision
    
4. Implement collision callbacks in both **3D and 2D** (with the correct method names)
    
5. Understand the “why didn’t my callback fire?” rules:
    
    - collision needs a **non-kinematic Rigidbody**
        
    - trigger needs at least one **Rigidbody (kinematic ok)**
        
6. Use Physics Materials to shape “feel” (slippery, sticky, bouncy)
    

