# Naval scripting - task groups on the map

How to script naval task groups (carrier groups, battle groups, U-boat packs) for an arena.
Since v968f13n a position can be written as the **map square the game's own map shows** (`61,BM`).
Everything that worked before still works unchanged.

## 1. Where a script lives

| Place | Used for |
|---|---|
| Arena page on the website, box **"Naval task groups"** | That one arena. Wins over the map's file. |
| `mapdata/fleets_trnNN.json` | Every arena on terrain NN that has no script of its own. |

`{"groups": []}` in the arena box = no task groups in that arena. An empty box = the map's file.

## 2. A script in map squares

```json
{"groups": [
  {"name": "TF-16", "camp": 0, "flagship": "carrier", "escorts": ["cruiser", "cruiser", "battle"],
   "spawn": "61,BM", "heading": 90, "speed": 12,
   "patrol": ["61,BM", "61,BQ", "65,BQ", "65,BM"], "loop": true},
  {"name": "Kido Butai", "camp": 4, "flagship": "carrier", "escorts": ["cruiser", "battle"],
   "patrol": "70,AC 70,AG 74,AG 74,AC"}
]}
```

Read the squares off the in-game map: the **number is the row** (down the side), the **letters are the column** (along the top).

## 3. Writing a position

A position - `spawn`, each point of `patrol`, a front station, and every position on the ship console - can be written three ways. They can be mixed freely.

| Form | Example | Meaning |
|---|---|---|
| Map square | `"61,BM"` (also `61BM`, `61-BM`, `BM61`, or `[61, "BM"]`) | The middle of that 2 km square. |
| World metres | `[-7300, 1581]` | Exactly that point (x east, y north). As before. |
| Mark | `"north_gap"` | A point dropped from the cockpit with `##mark north_gap`. As before. |

What the server does with a square:

- **Open sea:** the middle of the square.
- **The middle is land, or within 600 m of land:** the spot of that same square with the most sea room. The label stays true - the ship is still in the square you wrote. `navy script <room>` tells you when this happened.
- **The square is all land, or not on this map:** the group is **not raised**, and you are told why: on the website when you save, in `navy script <room>`, and in the server log (`FLEET`).

A square is 2 km across. For a spot that must be exact (a harbour mouth, a narrow channel) use metres or a `##mark`.

**Maps have different sizes**, so the same label is a different place on a different map, and a square that exists on one map may not exist on another:

| Map edge | Squares | Rows | Columns | Maps |
|---|---|---|---|---|
| 65 km | 32 x 32 | 1..32 | A..AF | Pacific Island, Five Towers, Bowl, Canyon, KOTS / MKOTS Arena |
| 131 km | 64 x 64 | 1..64 | A..BL | Ocean, Circle, Big Circle, Mountains, Volcano, North Cape, NAW, Desert NAW |
| 262 km | 128 x 128 | 1..128 | A..DX | all the others |
| 524 km | 256 x 256 | 1..256 | A..IV | Korea, Korea Snow |

## 4. The keys of a group

| Key | Default | Meaning |
|---|---|---|
| `name` | (needed) | Shown in messages and on the console. |
| `camp` | 0 | 0 US, 1 GB, 2 SU, 3 GE, 4 JP. |
| `flagship` | `carrier` | `carrier`, `battle`, `cruiser`, `cargo`, `uboat`, or a class id. A carrier is a spawn field for navy aircraft. |
| `escorts` | none | A list of the same type words. |
| `formation` | ring (a carrier: escorts round a 2,000 yd circle) | `ring`, `column` or `line`. |
| `spacing` | 700 | Metres between ships. |
| `spawn` | first patrol point | Where the group is raised. |
| `heading` | 0 | Degrees, 0 = north, 90 = east. |
| `speed` | 10 | Metres per second (12 = about 23 knots). |
| `patrol` | none | The points the flagship steams, in order. A list, or one line of squares: `"61,BM 61,BQ 65,BQ"`. |
| `loop` | true | true = round and round; false = there and back once. |
| `station` | - | `"front"` = when raised, the group takes the checked open-sea square (`"stations"` of the script) nearest the enemy on its own side. Its own patrol is the fallback. |
| `port` | - | Scene number of the group's home port (where escorts go when the flagship is lost). |
| `respawn` | - | `false` = not raised again once lost, until the arena is reset (carrier battles). |
| `respawn_min` | - | Minutes away after a loss; counted only with console `navy respawn script` (otherwise the hangar repair time). |
| `enabled` | true | `false` switches the group off. |

A group needs `spawn` or `patrol`.

**No task groups in an arena:** write `{"enabled": false, "groups": []}` as the arena's fleet script. Saving it takes the groups that are at sea off it.

**Map rotation:** an arena's own script is written for its home map. On the other maps of its rotation each map's own file (`mapdata/fleets_trnNN.json`) is used instead - except a script that lets nothing sail (the line above, an empty `groups`, or every group `"enabled": false`), which holds on every map (v968f13t).

## 5. Console helpers

| Command | What it shows / does |
|---|---|
| `navy script <room>` | The script the arena uses, group by group, with every point as a map square; what is not raised and why. |
| `navy grid <room>` | The same script rewritten in map squares, ready to copy (a square = its middle, up to 1.4 km from a point written in metres). |
| `ship grid <room> 61,BM` | One square: its middle in metres, water or land, and where a ship sent there would go. |
| `navy spawn <room> <name\|all>` | Raise a group now. `navy list`, `navy del <gid\|all>`, `navy reload` (re-read the mapdata files). |
| `ship spawn <room> <class> 61,BM [camp] [hdg]` | One ship at a square (or `x y`, or a mark). |
| `ship goto <onum> 61,BM [mps]` / `ship route <onum> <mps> 61,BM 61,BQ ..` / `ship move <onum> 61,BM` | Send or place a ship; each point in any of the three forms. |
| `##pos` (in the arena, sysops) | Where your plane is, in metres and as a map square. `##mark <label>` keeps it. |

## 6. Checking a script before the event

1. Paste it into the arena's **Naval task groups** box and save. A square that cannot be used is refused with the reason.
2. `navy script <room>` - read the "on the map" line of each group against the game map.
3. `navy spawn <room> all` (or enter the arena) and look at the map: the group box should sit in the first square.
