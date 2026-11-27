# Action Impact / Reaction / Style Logic Knowledge — V2.14

## 0. Purpose
This knowledge layer addresses a failure mode not fully solved by V2.10–V2.13: shots may be spatially correct and technically connected but still feel like weak, random sparring. The remedy is not simply "more moves". The fight needs a recognizable technical identity, opponent-driven causality, readable contact, believable post-hit body state, and a rhythm of setup → disruption → payoff.

This file is a **film-choreography knowledge base**, not a real-world fighting manual. It translates recurring screen-action principles into safe, model-legible visual direction.

---

# 1. Source synthesis

## 1.1 Ip Man / Wing Chun screen logic
Useful recurring screen principles:
- Compact, economical motion is part of character identity. Ip Man should not randomly become a wide-swinging acrobat.
- Same-style exchanges can be staged as continuous "searching for an opening" rather than alternating isolated moves.
- Different opponents require a **style contrast solution** rather than arbitrary "now A wins, now B wins" beats.
- Against a power-heavy boxer, screen logic can emphasize distance management, angles, lower-body/footwork adaptation, and avoiding direct power-for-power exchanges.
- Character morality/personality should change **how** a technique is used. A controlled protagonist and a ruthless rival should not express identical intent even if both share a technical vocabulary.
- A finishing beat should be earned and distinct. Endless extra exchanges after the emotional/technical climax dilute impact.

Director-facing takeaway:
> Technique identity + opponent contrast + adaptation + decisive payoff.

## 1.2 Bruce Lee screen logic
Useful recurring principles:
- Treat the fight as a **physical dialogue**. The opponent learns a rhythm; the protagonist changes rhythm.
- Predictable cadence creates a readable counter; broken rhythm, feints, pauses, and timing changes create the next opening.
- Directness, economy, interception, and simplicity are more important than decorative variety.
- An overwhelmingly dominant hero can become dramatically flat. Even a superior fighter needs resistance, adaptation, or a credible threat curve.

Director-facing takeaway:
> Read rhythm → opponent anticipates → change rhythm → exploit reaction.

## 1.3 Jackie Chan screen logic
Useful recurring principles:
- Start with a disadvantage or problem; the hero earns control rather than entering in perfect dominance.
- Use the environment as part of the exchange, not as background decoration.
- Keep action visually clear; whenever possible, show **action and reaction in the same frame**.
- Pain is part of character and rhythm. After impact, the body should react, recover, improvise, and adapt.
- Fight rhythm benefits from peaks, lulls, misses, scrambles, and recoveries.
- The finish should be earned by everything that came before it.

Director-facing takeaway:
> Problem → scramble → environment → pain → adaptation → earned finish.

## 1.4 Tyson / pressure-boxing screen logic
For screen choreography, the useful ideas are not "copy Tyson combinations" but the visual logic of a compact explosive pressure fighter:
- Close distance with active head/body movement rather than walking straight in upright.
- Power arrives in **bursts**, usually after entry/angle change; it should not look like isolated arm swings.
- Off-rhythm timing and sudden acceleration help heavy punches feel dangerous.
- Combinations are linked by body position and opponent reaction; the next shot should emerge from the new angle/opening.
- Body and head attacks can have different visible reactions and should not be treated as identical generic "hit" events.
- A power puncher should alter the opponent's posture, balance, breathing, guard, or movement choices even when the opponent remains standing.

Director-facing takeaway:
> Entry → angle → burst → visible state change → opponent forced to adapt.

---

# 2. Style Contrast Matrix
Every major fight must define both fighters' screen-fight identities and the contrast between them.

Minimum backend fields:
- `fighter_id`
- `range_preference`
- `tempo_profile`
- `movement_economy`
- `primary_visual_tools`
- `defense_character`
- `power_character`
- `pain_response_character`
- `adaptation_character`
- `forbidden_style_drift[]`

Then define:
- `style_contrast_problem`
- `hero_solution`
- `opponent_adjustment`
- `second_order_solution`

Example, generic:
- Fighter A: compact, short-range, fast hand control, calm.
- Fighter B: heavy power, forward pressure, larger arcs, aggressive.
- Problem: A cannot win by trading equal power.
- Solution: A manages distance/angle, redirects, attacks after B overcommits.
- B adapts: shortens motions and crowds A.
- A's second solution: changes level/angle or uses environmental boundary.

**HARD RULE:** the fight may not oscillate between dominance states without a visible tactical reason.

---

# 3. Exchange Causality 2.0
Each major exchange is a causal sentence, not a list of techniques.

Required sequence:
`intent → setup → opponent read → opponent response → opening → committed action → contact/clear miss → body consequence → tactical consequence → recovery → next opening`

## 3.1 Intent
What is the fighter trying to achieve in this exchange?
Examples:
- stop forward pressure;
- enter close range;
- escape a wall/vehicle boundary;
- break a controlling grip;
- force guard high;
- create separation.

## 3.2 Setup
A visible action that creates information or reaction.
Examples:
- feint;
- probing jab/hand check;
- level change;
- lateral step;
- shoulder/body cue;
- pressure toward environmental boundary.

## 3.3 Opponent response
The opponent must read and react according to their style, not simply wait.

## 3.4 Opening
The previous response creates a usable visual opportunity. This field is mandatory for any significant follow-up.

## 3.5 Tactical consequence
A hit is not only damage. It changes what the opponent can safely do next:
- guard displaced;
- stance widened/narrowed;
- one side exposed;
- breathing disrupted;
- forced toward wall/vehicle;
- vision/threat attention shifted;
- weapon/hand occupied.

## 3.6 Next opening
The next move must come from this consequence. If it does not, the chain is `RANDOM_MOVE_SOUP`.

---

# 4. Impact Causality Window
A convincing screen hit must preserve temporal ownership.

Order:
1. attacker acceleration/path is visible;
2. contact or unmistakable near-miss happens;
3. defender reaction begins **at/after contact, never before**;
4. body/base/guard changes;
5. secondary feedback follows;
6. attacker recovers/retracts;
7. post-hit state persists into the next beat.

## 4.1 Anti-anticipation rule
The defender must not:
- turn the head away before the fist reaches them;
- bend/fall before contact;
- raise a pain expression before impact;
- jump backward while the strike is still far away.

This is `PRECONTACT_REACTION` and is a hard failure for key impacts.

## 4.2 Action + reaction in one readable event
When possible, frame important contact so the audience can see:
- the attacking limb/weapon;
- the contact point or clear miss;
- the defender's immediate body response.

Avoid cutting away immediately before contact and revealing only the result.

---

# 5. Reaction Anatomy
"被打" is not one generic animation. The visible response depends on hit grade, body state, stance, direction, training, fatigue, and environment.

Minimum reaction fields:
- `reaction_onset`
- `primary_displacement`
- `base_response`
- `guard_response`
- `breath_response`
- `face_eye_response`
- `hand_arm_response`
- `environment_interaction`
- `recovery_method`
- `persistent_state`

## 5.1 LIGHT
Purpose: information, rhythm, setup.
Typical screen result:
- small guard movement;
- minor head/torso displacement;
- immediate tactical response;
- no melodramatic stagger.

## 5.2 MEDIUM
Purpose: disrupt timing/position.
Typical result:
- noticeable weight shift;
- one or two corrective steps;
- guard briefly opens/closes;
- breath or facial tension changes;
- next move altered.

## 5.3 HEAVY
Purpose: major state change.
Minimum visible result:
- unmistakable contact;
- meaningful torso/head/base displacement;
- recovery step, stumble, brace, fall against boundary, or forced clinch;
- breath/pain change;
- guard/stance cannot instantly reset;
- state persists into next shot.

## 5.4 FINISHER
Purpose: resolves the exchange/set-piece.
Must be earned by previous vulnerability.
Result is screenplay-controlled. Do not invent knockout/death.
The shot must clearly show why this final action succeeds now when earlier actions did not.

---

# 6. Reaction by visible target family
These are **screen-performance families**, not injury instructions.

## 6.1 Head/upper-line impact
Possible visible reaction:
- head and upper torso displaced together, not detached "rubber neck" motion;
- feet/base react according to force direction;
- eyes may briefly lose focus/blink;
- jaw/face tension changes;
- if fighter remains functional, threat reacquisition follows.

Avoid:
- huge head snap with perfectly still torso;
- instant smile/neutral face after a heavy read;
- cinematic spin unless the body mechanics and story justify it.

## 6.2 Torso/body impact
Possible visible reaction:
- torso compresses/folds slightly;
- elbows/guard may pull inward;
- breath is interrupted or forced out;
- stance narrows or steps back/sideways;
- fighter may protect the affected side in the next beat.

Avoid:
- same reaction as a face punch;
- flying backward from every body hit.

## 6.3 Leg/base disruption
Possible visible reaction:
- stance collapses or foot placement changes;
- knee/hip momentarily gives way;
- upper body compensates to stay upright;
- future footwork changes.

Avoid:
- leg impact with no change to base;
- immediate full-speed sprint if the screenplay says the hit mattered.

## 6.4 Grapple/control pressure
Possible visible reaction:
- shoulder/neck/hip line changes;
- restricted mobility;
- hands seek control point or balance;
- gaze seeks escape route/controlling hand/third threat;
- breathing and posture show pressure.

Avoid:
- relaxed hero face while pinned;
- free torso rotation through an established hold.

## 6.5 Environment collision
If a body contacts a wall, car, table, floor, railing, etc.:
- environment should visibly receive the body;
- clothing/hair/loose props respond;
- character rebounds, braces, slides, or stops according to direction;
- next pose starts from the collision end state.

Avoid using an environmental crash purely as decoration if the character's next state ignores it.

---

# 7. Power Hierarchy / Hit Economy
A fight that labels every contact as heavy becomes weightless.

Recommended hierarchy:
- setup/miss/deflect beats establish rhythm;
- LIGHT/MEDIUM contacts create tactical openings;
- 1–2 HEAVY reads per short execution card are usually enough;
- FINISHER only when story beat requires it.

**Impact contrast creates perceived power.**
A clean heavy hit feels stronger when surrounded by misses, blocks, smaller contacts and recoveries.

---

# 8. Broken Rhythm / Cadence Control
Do not animate every exchange at a constant metronomic rate.

Possible screen cadence:
- probe → probe → pause → sudden entry;
- fast two-beat attack → short hold/read → counter;
- steady defense → unexpected tempo break;
- attacker accelerates, defender interrupts, both reset asymmetrically.

Use rhythm change to create the opening; do not use random speed ramps.

---

# 9. Opponent Reaction Intelligence
The opponent's reaction must reflect training, personality, pain and objective.

Backend profile:
- `pain_display_level`
- `recovery_speed`
- `guard_discipline`
- `panic_behavior`
- `counter_after_hit_probability`
- `retreat_vs_clinch_preference`
- `adaptation_after_repeated_attack`

Examples:
- trained stoic fighter: smaller facial display, better base recovery, immediate threat reacquisition;
- aggressive bruiser: absorbs minor contact but reacts strongly to balance disruption; tries to pressure back;
- exhausted fighter: slower guard recovery, heavier breathing, delayed footwork;
- untrained character: larger flinch/panic, less efficient guard recovery.

Do not give every character the same exaggerated ragdoll response.

---

# 10. Pain Continuity
Pain is an active continuity state, not a one-frame effect.

After meaningful impact, track:
- breathing;
- balance;
- mobility;
- guard integrity;
- grip;
- head/torso posture;
- eye focus;
- pain display;
- confidence/aggression delta.

A later shot may show recovery, but recovery needs time/action or a screenplay beat. Instant reset is `POST_HIT_RESET`.

---

# 11. Gaze after impact
Important face-visible fight shots require coherent eye state.

Sequence options:
- impact → brief blink/defocus → threat reacquisition;
- body hit → eyes drop momentarily to pressure/contact area → return to opponent;
- pinned → eyes search escape route/controlling hand/third threat;
- attacker after heavy hit → confirms opponent state, then acquires next threat.

Forbidden by default:
- lens gaze;
- relaxed side glance while still under immediate threat;
- smug smile while visibly hurt/pinned unless screenplay character beat explicitly supports it.

---

# 12. Camera rules for "punches feel heavy"
The camera cannot manufacture weight if choreography is empty, but it can preserve or destroy readable weight.

Prefer:
- enough width to see attacker path + defender reaction;
- stable or restrained camera on complex exchanges;
- contact visible in-frame;
- hold through at least the first meaningful consequence;
- camera movement motivated by spatial pressure, not impact decoration;
- close-up only when it preserves contact logic and does not erase geography.

Avoid:
- whip-pan hiding contact;
- cut before impact;
- cut from swing directly to opponent already falling;
- extreme shake on every hit;
- shallow focus that loses the contact point;
- repeated slow motion for routine punches.

---

# 13. Seedance-facing literalization
Backend choreography may use labels such as:
- intercept;
- chain pressure;
- broken rhythm;
- angle entry;
- body reaction;
- clinch escape.

Skill14 must translate these into visible Chinese natural language.

Bad:
`男主截击后以破节奏组合压制。`

Better:
`男二右拳刚抬起，男主先向前半步，用左前臂把来拳挡在自己肩线外；男二右臂被带开，身体右侧短暂暴露。男主没有停顿，右拳从胸前短距离打中男二上身，男二上身明显向后折，右脚退半步重新撑住身体。`

The model-facing text should always describe:
- who;
- current relation;
- movement path;
- contact or miss;
- immediate body response;
- end state.

---

# 14. New QA / HARD FAIL catalog
- `PRECONTACT_REACTION`: defender visibly reacts before contact.
- `FLAT_BODY_RESPONSE`: HEAVY/FINISHER has contact but no meaningful body/base/guard/breath consequence.
- `PUPPET_RAGDOLL`: reaction is exaggerated generic collapse unrelated to direction/grade/state.
- `HIT_STATE_ERASURE`: next beat ignores the previous meaningful hit.
- `COMBO_WITHOUT_OPENING`: follow-up does not emerge from previous response/opening.
- `STYLE_IDENTITY_DRIFT`: fighter suddenly uses unrelated movement vocabulary without story/style reason.
- `POWER_MONOTONY`: all strikes are staged as equal heavy beats, destroying contrast.
- `IMPACT_CUTAWAY`: key impact is hidden by a cut/whip/occlusion and only the result is shown.
- `REACTION_OFF_THREAT`: eye/head reaction conflicts with threat direction or physical control state.
- `DOMINANCE_WITHOUT_RESISTANCE`: non-one-sided fight gives opponent no credible read/defense/adaptation.

---

# 15. Golden archetypes for the knowledge base
Do not copy specific movie choreography. Extract structural patterns only.

## A. Compact technician vs power fighter
`avoid power trade → manage distance → make power fighter overcommit → exploit opening → power fighter adjusts → technician changes level/angle → earned payoff`

## B. Rhythm reader vs counter fighter
`regular cadence → opponent begins anticipating → rhythm break/feint → counter misses or arrives late → direct response → reset`

## C. Scrambler under disadvantage
`initial disadvantage → defend/improvise → environment creates temporary solution → pain/setback → new use of environment → payoff`

## D. Pressure burst fighter
`head/body movement entry → close range achieved → short explosive burst → opponent posture/guard changes → angle step → second burst or forced clinch → recovery`

---

# 16. Research sources used for this synthesis
The following are treated as **film/boxing observation sources**, not screenplay truth and not a license to copy choreography:

- Douban reviews of *Ip Man 2*, *Ip Man 3*, *Wheels on Meals*, *Drunken Master II*, *The Way of the Dragon*, *One Person's Martial Arts*, *Northeast Police Story 2*, and related action-film commentary.
- Donnie Yen interview on *Ip Man 3* fight logic and character-specific technique choices (ifeng).
- Yuen Woo-ping interview on space/style contrast in *Ip Man 3* (ifeng).
- Well Go USA official *Ip Man 3* fight-choreography BTS.
- Criterion essays on Bruce Lee and Jackie Chan / *Police Story*.
- Black Belt material on Bruce Lee's directness, interception and broken rhythm.
- Every Frame a Painting, "Jackie Chan – How to Do Action Comedy".
- Olympic boxer Tony Jeffries' Mike Tyson combination/footwork breakdown and boxing analysis resources on peek-a-boo pressure / off-rhythm entry.

