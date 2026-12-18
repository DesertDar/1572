# Rules interpretations and things to proofread

The rulebook (v r0120, Mike Heiman, 2016) is a clear but unfinished draft: a few passages contradict each other
and some situations aren't covered.  Every decision I had to make is listed here.  **If you disagree with one,
tell me and it's a one-line change** (the ones marked "toggle" are already switches in `lost_expedition/state.py`).

## A. Discrepancies inside the source material

| # | Problem | What the engine does |
|---|---|---|
| A1 | Phase 11 says you lose if you haven't arrived "by turn 4 (6 weeks)"; everywhere else says 42 turns. | 42 turns (toggle: `Rules.max_turns`). You lose at the end of Phase 11 of day 42. |
| A2 | The Phase 7 text says an Interest triggers on an Exploring roll of **11+**, but both the page-1 chart and the Board.jpg chart say **10+**. | **10+** (the chart). Edit `data/tables.json` if you'd rather use 11+. |
| A3 | The icon legend says "Roll 1d6 on the Mapping Table for each ? result rolled during Planning". Phase 3 says Mapping is 2d6 and "?" is the WILD. | Ignored as a leftover from an older version. |
| A4 | The Native Contact table mentions immunity to "Ambush" (Lagos De Oro) but there is no Ambush result anywhere. | Lagos De Oro gives Fever immunity only. |
| A5 | Board.jpg uses one tent icon for both *Village* and *Peaceful Village*; the PDF has two different icons. | Followed the PDF: Exploring 6-7 and Native 6-8 = Village; Native 10 and 11+ = Peaceful Village. |

## B. Situations the rules don't cover (my defaults)

| # | Situation | Default |
|---|---|---|
| B1 | Can you move into a hex you haven't mapped? | **No** (toggle: `must_map_before_moving`). The three pre-drawn mountain hexes count as mapped, so on Day 1 you can go south into the second mountain. |
| B2 | Do the three pre-drawn mountain hexes score as "mapped"? | **No** (toggle: `count_prefilled_in_score`). |
| B3 | WILDs used to break a Fever. | **All** WILDs rolled that day are used up (toggle: `fever_break_consumes_all_wilds`; if off, only 3 - or 2 for the Doctor - are used and you assign the rest). |
| B4 | Where does a Trail go? | Between your hex and an adjacent hex; you choose the side (automatic if only one is possible). A trail can't go on a Cataract. **Updated 2026-12-16** on the designer's ruling (BoardGameGeek thread, relayed by the app's author): the far hex may be **unmapped**, and then it becomes a **jungle** hex (mapped, worth 1 point, no Mapping roll). Before this date only mapped hexes were allowed; older saves keep that (`trail_to_unmapped` = false in their rules). |
| B5 | Cartography's trail ("once per hex if you end Phase 12 with 3+ Movement Progress"). | Offered at the very end of the day, after the journal, once per hex. |
| B6 | Archeology ("trails always lead to an Interest in the next hex if the terrain is different"). | When a trail is placed, the hex at its far end gets an Interest roll if its terrain differs from yours and it has no Interest yet. |
| B7 | An Interest result in a hex that already has one. | Ignored ("each hex is limited to 1 Interest"). |
| B8 | The printed Interest icon hex (6,0). | Rolled immediately when you first move into it in Phase 9 (the rules put Phase 7 *before* Phase 9, so I resolve it on arrival). |
| B9 | Lagos De Oro placement ("3 hexes halfway between you and the Delta"). | The engine offers up to 4 triangles of three mutually adjacent, unmapped hexes closest to the halfway point (never your hex or the Delta); you pick. The three hexes score as one mapped hex and count as one hex for movement. |
| B10 | Several Advanced Empire results. | Each one places a city in the hex where it was rolled; being within 2 hexes of **any** city means rolling 1 die for Native Contact. |
| B11 | Predict Eclipse while near an Empire. | You still choose any result from the 6 rows. Charges stack. |
| B12 | Musket rerolls. | One per phase, offered only if you have a Musket and the result isn't already the best row. Diego's +1 is offered only when it actually changes the result, and applies to the current total (a Musket reroll discards it). Military's +2 applies to the rerolled total. |
| B13 | Doctor's "Death icons remove Food instead of Conquistadors". | A skull result costs 1 Food (min 0). Starvation and Morale collapse still cost Conquistadors. |
| B14 | Botany "immune to fever icons". | The whole icon is ignored, including the Morale loss. |
| B15 | River bonus ("+1 when you enter a downstream river hex from an upstream hex"). | Applies whenever you move from one river hex to a later one in the river's downstream order. The river's hexes were traced from the picture: `0,2 -> 1,1 -> 2,2 -> 3,1 -> 4,2 -> 5,1 -> 6,2 -> 7,3 -> 8,2 -> 9,1 -> 10,2 -> 11,3 -> 12,2 -> 13,3 -> 13,5 -> 14,6`. |
| B16 | Cataract ("downstream side of your hex"). | The side between your river hex and the next river hex downstream. It blocks movement and trails. |
| B17 | Migration ("skip the Ration phase while in and adjacent to this hex"). | Within 1 hex of the Migration hex you skip rations; you may spend a Musket to refill Food to 6. |
| B18 | Trackers. | All five stay between 0 and 6; excess is discarded. Movement Progress can't go below 0. |
| B19 | Ending. | Entering the River Delta wins immediately. Score = hexes mapped + Conquistadors left + 2 per Natural Wonder (the last two only if you win). |
| B20 | A Fever result while the party already has a Fever. | Applies again (-1 Morale), exactly as the rulebook words it ("You immediately lose 1 Morale"); there is no exception. The app's author considered ignoring repeats as a house rule and decided against it (2026-11-23). |
| B21 | Princess Kantyi ("Reroll 1s and 2s on either/both dice"). | The reroll is the player's choice. After each Native Contact roll with a 1 or 2 showing, you pick which of those dice to reroll (any, all, or none); a die showing 3-6 can't be picked. The chosen dice are rerolled once together. Applies again if a Musket reroll is spent. Saves made before 2026-12-08 keep the old always-reroll behaviour (`kantyi_optional` = false in their rules); new games default to optional. Changed at the app author's request 2026-12-08. |
| B22 | A Cataract or Trail on a side of the Lagos De Oro lake. | The lake counts as one hex for mapping, Interests and scoring, but a Cataract or Trail still sits on one particular **side** (the edge between two hexes). A river hex that touches two lake hexes can therefore still enter the lake across the side that has no Cataract; a Trail's 3-cost discount applies only to the side it was placed on. Moving needs at least one open side. Changed 2026-12-18 after a play-test bug (a Cataract on the side to one lake hex wrongly blocked the whole lake). |

## C. Please proofread: the tables as I transcribed them

Compare these with your sheet (Board.jpg).  A single wrong row is easy to fix, and much easier to catch now.

**Movement** (2d6; Musket reroll allowed)

| Roll | Result |
|---|---|
| 3 or less | Accident / death / desertion |
| 4-5 | Movement Progress +1, Fever |
| 6-8 | Movement Progress +1, Morale -1 |
| 9 | Movement Progress +1 |
| 10 | Movement Progress +2 |
| 11 | Movement Progress +2, Movement Progress +1 |
| 12+ | Movement Progress +2, Movement Progress +2 |

**Mapping** (2d6; no Musket)

| Roll | Result |
|---|---|
| 2 or less | Terrain: swamp |
| 3 | Terrain: hills |
| 4 | Terrain: mountains |
| 5 | Terrain: jungle |
| 6-9 | Terrain: same |
| 10 | Terrain: forest |
| 11 | Terrain: lake |
| 12+ | Terrain: plains |

**Exploring** (2d6; Musket reroll allowed)

| Roll | Result |
|---|---|
| 2 or less | Accident / death / desertion |
| 3 | Fever |
| 4-5 | Movement Progress -1 |
| 6-7 | Village |
| 8 | Morale +1 |
| 9 | Trail |
| 10+ | Interest |

**Native Contact** (2d6; Musket reroll allowed)

| Roll | Result |
|---|---|
| 4 or less | Advanced Empire |
| 5 | Fever |
| 6-8 | Village |
| 9 | Trail |
| 10 | Food +1, Peaceful Village |
| 11+ | Cache (+1 Food, Muskets, Morale), Peaceful Village |

**Hunting** (2d6; Musket reroll allowed)

| Roll | Result |
|---|---|
| 3 or less | Accident / death / desertion |
| 4 | Morale -1 |
| 5 | Morale -1, Food +1 |
| 6-8 | Food +1 |
| 9-10 | Food +2 |
| 11+ | Food +2, Morale +1 |

**Interests** (2d6; no Musket)

| Roll | Result |
|---|---|
| 3 or less | Lagos De Oro |
| 4 | Ruined Mission |
| 5 | Migration |
| 6-8 | Natural Wonder |
| 9 | Predict Eclipse |
| 10 | Princess Kantyi |
| 11+ | Diego Mendoza |

Other values: terrain modifiers (Mountains: Movement -1, Hunting +1 / Hills: Movement -1, Native Contact +1 /
Forest: Hunting +1 / Plains: Movement +1 / Jungle: Movement -1, Exploring -1 / Swamp: Movement -1 / Lake: Movement +1),
Morale by direction of travel (N -1, NE +1, SE +3, S +1, SW -1, NW -3, no move -1), Interest descriptions and
expedition-type bonuses all live in `lost_expedition/data/tables.json`.
