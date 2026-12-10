# SensorGuard live demo: the full script

**What this is:** everything to do and everything to say during the live demo, line by line, including the small talk
while you wait, pass from one attack to the next, or reset.
**Style:** role-play. You play the attacker, then step out of the role to explain how you were caught.
**Length:** **4 minutes**, waits and clicks included (about 490 spoken words: about 3:28 at a calm pace, plus about 30 to 40 s of shortcut waits and window switches). Extras are listed separately and are not in the 4 minutes.
**Screens:** you first show **both** interfaces, then the projector shows **only the dashboard**. From then on you click
the attacker console on your laptop, where the jury cannot see it, so you name each attack as you launch it.

How to read it:

| Mark | Meaning |
|---|---|
| **DO** | What you click. "Console" = attacker console on your laptop (port 8092). "Dashboard" = projector (port 8090) |
| **WATCH** | What appears on screen, and when (times measured at 1 simulated day per second) |
| **SAY** | Your words, written the way people talk. Change the wording freely; keep the facts |
| **FILL** | Small talk for a wait of a few seconds. Use one line, not all |
| **IF** | What to do if the screen does not do what you expect |

> **Shortcuts (new):** the console has three **Demo shortcut** buttons, also on the keys **1**, **2**, **3**. One press
> stops the previous attack, lets the days run, launches the next attack on its rehearsed sensor, and **pauses the
> days by itself** the moment the dashboard shows the catch: the first rejected packet, Clay turning magenta, or LEDGER
> BROKEN. It takes about 3 to 5 s. Other keys: **P** pause or resume, **S** stop the attack. Pressing any button by
> hand cancels a running shortcut. This script uses the shortcuts; the manual clicks are given in brackets as a
> fallback.
>
> **Keys need the console window in focus:** after you click on the dashboard (to close a card or open Curves), click
> once on an empty part of the console before pressing a key.

> **Golden rule:** launch while the days run, **pause to talk, stop before the next attack.** If you are lost, read the
> incident timeline at the bottom of the dashboard out loud: it says what happened in plain words.

---

## 0 · Backstage, 10 minutes before (the jury sees nothing)

1. Docker Desktop is running. In `D:\tsyp`: `docker compose up -d`, then `docker compose --profile sensors up -d`.
   If the code changed since the last build, run `docker compose --profile sensors build` first.
2. Projector: dashboard `http://localhost:8090`, full screen with **F11**. On a small projector, **Ctrl −** until the
   whole map and both side panels show.
3. Laptop: attacker console `http://localhost:8092` (user `attacker`).
4. On the console: **Reset demo**, wait about 6 s (up to 12 s), then **Pause days**.
5. The dashboard opens the **"Nothing caught · Every check passes"** card, because you just paused. Leave it open: you
   will use it in the introduction.
6. Check: **5 online of 5**, all green, **0 packets rejected**, day **2024-06-15**, "Ledger intact", "No incidents
   recorded", badge **Live**, **Follow alerts** ticked.
7. Backup video ready: `SensorGuard-live-demo.mp4` (wordcue `films/sensorguard-p2-demo/build`).
8. Put the attacker console on the projector (window or screen mirror) for the first minute.
9. On the console, check that the **Demo shortcuts** box shows three red buttons and the line "Keys: 1, 2, 3 run a
   scene · P pause or resume · S stop the attack". If not, the containers run an old image: `docker compose
   --profile sensors build`, then `docker compose --profile sensors up -d`, then **Ctrl+F5**.

---

## How to play it: two roles

You play **two characters**, and the jury should always know which one is talking.

| Mark | Role | How to play it |
|---|---|---|
| 🎭 **ATTACKER** | You, the attacker, in character | First person, a bit cocky, short lines. Look at your laptop or at the jury with a small smile. Say it like you expect to win |
| 🛡️ **DEFENDER** | You, stepping out of the role to explain | Your normal voice. Point at the screen. Calm, clear, factual |

Switch roles with something small and visible: turn from the laptop to the screen, or take one step toward it. **Do
not overact.** One tone change is enough. The fun is in the attacker losing every time.

---

## 1 · Hand-over from the talk *(0:10)*

**SAY** 🛡️ → 🎭
> "Okay, enough slides. For the next four minutes, I'm the attacker. My goal: sneak fake weather data into this
> system without anyone noticing."

---

## 2 · The attacker console *(0:25, on the projector)*

**DO** Point, do not click.

**SAY** 🎭
> "This is my console. It only runs on this laptop: my little hideout."
>
> "I've got three ways in. I can sit on the network, I can hack a sensor, or I can break into their server."
> *(point at the three groups)*
>
> "And these three buttons launch my attacks. They pause the clock the moment I get caught… if I get caught. The
> defender has no idea I'm coming." *(point at the Demo shortcuts box)*

**DO** Switch the projector to the **dashboard**. It stays there until the end.

---

## 3 · The dashboard *(0:25, days paused)*

**WATCH** The card **"Nothing caught · Every check passes"** is over the map.

**SAY** 🛡️
> "And this is the other side: the defender's screen. Whenever I pause, this card tells you who caught me. Right now?
> Nothing to catch."

**DO** Close the card (**×** or **Esc**), then click once on the console so the keys work.

**SAY** 🛡️
> "Five real weather stations in Kansas, each sending one signed reading a day. Green means trusted, amber
> suspicious, magenta quarantined." *(circle the map, then the legend)*

---

## 4 · Start the clock *(0:10)*

**DO** Console: press **P** (or **Resume days**).

**SAY** 🎭
> "Let me start the clock: one day per second, real 2024 readings. Everything's green… for now."

**WATCH** Days move, readings accepted goes up. Wait 2 to 3 s.

---

## 5 · Attack 1: the network *(0:40)*

**DO** Console: press **1**. *(By hand: Rocky Ford → LAUNCH "Change a value on the link" → Pause days at the first
rejection.)*

**SAY** 🎭 (as you press)
> "Attack one. I'm on the wire between Rocky Ford and their base station, pushing every temperature up twelve
> percent. Small. Believable."

**FILL** (about 3 s, until the days pause by themselves)
> "Keep an eye on the rejected counter… and… there it is."

**WATCH** Days paused. Card: **"Caught at the door: layer 1"**, Rocky Ford, **PACKETS BLOCKED**.

**SAY** 🛡️
> "Caught right at the door. Every packet is signed with the sensor's own key. I changed one number, the signature
> broke, and the packet got thrown out."
>
> "And Rocky Ford stays green, because nothing false was ever stored." *(point at tile 3, then the proof box)*

**SAY** 🎭
> "Okay. Lesson learned: without the key, I can't win on the network."

*(If tile 2 says **Watching** and someone asks: "One detector is close to its limit on the real data, but trust is
still green, so nothing happens.")*

---

## 6 · Attack 2: the hacked sensor *(1:00)*

**DO** Console: press **2**. *(By hand: Stop attack, Resume days, Clay → LAUNCH "Hack the sensor: step +12 %" →
Pause days when Clay is magenta.)*

**SAY** 🎭 (as you press)
> "So I get the key. I hack Clay, up here. Now every fake value I send is signed perfectly. Go on, catch that."
> *(point at Clay, top left)*

**FILL** (about 4 s, until the days pause by themselves)
> "Watch Clay… amber… magenta."

**WATCH** Days paused. Card: **"Caught by the witness: layers 2 and 3"**, Clay, **QUARANTINED**.

**SAY** 🛡️
> "The signature check passed: these packets are authentic. But signed doesn't mean true."
>
> "What caught me is NASA POWER: satellite-based weather for the same place and day. I can hack a sensor in a
> field. I can't hack NASA. Clay disagrees with it, and the detectors noticed."
>
> "Trust dropped fast, Clay got quarantined, and my fake data is out of every decision, even the farmer's
> irrigation advice." *(point at the response)*
>
> "And the neighbours? Advisory only. If I controlled a few stations, they could outvote an honest one. So they never
> get the final say." *(point at the dashed panel)*

---

## 7 · Attack 3: the server *(0:35)*

**DO** Console: press **3**. *(By hand: Stop attack, Resume days, Ashland Bottoms → LAUNCH "Break into the server" →
Pause days at LEDGER BROKEN.)*

**SAY** 🎭 (as you press)
> "Fine. Forget the sensors. I break into their server and quietly rewrite a temperature at Ashland from weeks ago.
> No packet. No network. Nothing to sign."

**FILL** (about 3 s)
> "The ledger gets checked every three seconds… there we go."

**WATCH** Days paused. Card: **"Caught by the ledger: layer 1"**, Ashland Bottoms, **LEDGER BROKEN**.

**SAY** 🛡️
> "Every stored reading is chained to the one before with a hash. I changed one, the chain broke, and it points right
> at me: entry …, Ashland." *(read the number from the proof box)*
>
> "And look: Clay, my hacked sensor, didn't even get a vote. Once you're quarantined, you lose your voice."
> *(point at the chip "Clay · left out: quarantined")*

**DO** Console: press **S** (stop the attack).

---

## 8 · Close *(0:35, said while Reset runs)*

**DO** Console: **Reset demo**. Do not wait for it: say the closing while it resets (about 6 to 12 s).

**SAY** 🎭 → 🛡️ (step away from the laptop, look at the jury)
> "Okay, I'm taking off the attacker's hat."
>
> "Three attacks, three places, three catches. On the network, the signature stopped me. In the sensor, NASA as a
> witness and the trust score caught me. In the server, the ledger caught me, down to the exact record."
>
> "And we're back to all green." *(point at the dashboard)* "Thank you, we're happy to take your questions."

---

## Only with extra time *(not in the 4 minutes)*

Use one of these only if you are clearly under time, or if a judge asks for it.

| Extra | Do | Say |
|---|---|---|
| Truth vs defence *(+10 s, after any attack)* | Glance at the green box on your console | 🎭 "My console knows the truth: they caught me on day … of the attack, … seconds after I launched it." |
| The curves *(+30 s, after attack 2)* | Dashboard: close the card, **Curves**; then **Map**; click the console again | "Here's the proof. The blue line is what Clay reports, and you can see it jump away from what NASA and its neighbours expect. On the right, its trust drops through both limits." |
| Slow recovery *(+10 s, after attack 2)* | – | "Clay stays magenta even after I stop, and that's on purpose. Trust drops fast but comes back slowly, so an attacker can't just pause for a day and be trusted again." |
| Weather is not an attack *(+30 s, after attack 3)* | **P** to resume; let the days reach about 18 July | "This is a real cold front: every station gets about nine degrees colder in three days. When it's the weather, all the stations move together. When it's an attacker, one moves on its own." (Not watched for colours in a live run. If a station changes colour: "Real weather can look odd to a detector sometimes. Trust comes back once the data agrees again.") |
| A sensor that just fails *(+20 s)* | Days running: **Rock Springs: ON, switch off**, then on again | "Not every silence is an attack. When I switch a sensor off, it sends a signed goodbye, so it goes gray straight away and nothing gets flagged." |

---

## Small talk bank (for any unexpected wait)

Use one line, then stop talking. Silence of 2 seconds is fine.

| Moment | Line |
|---|---|
| A page is slow to load | "This is all running live on this laptop: five sensor containers, a network link, our base station and the attacker." |
| Waiting for a catch | "Watch the counter on the left." / "Watch the colour of the station." |
| Waiting after Stop | "When an attack stops, nothing is erased: the incidents stay in the timeline." |
| Clay still red later | "Clay is still recovering from attack 2. Trust comes back slowly on purpose." |
| Between attacks | "Each attack I launch is written in a truth log on my side. The detectors never see it. We compare afterwards." |
| A judge looks at the gauge | "The gauge has two marks: amber at 0.58, magenta at 0.33." |
| The days look stuck | "The clock only moves while I let it. Right now I paused it." |

---

## If something goes wrong on stage

| You see | Do | Say |
|---|---|---|
| Banner "Simulation finished" | Console: **Reset demo** | "The run reached the end of 2024. I start it again." |
| Banner "Waiting for sensors" | Laptop: `docker compose --profile sensors up -d` | "The sensors are restarting, a few seconds." |
| Dashboard badge "Reconnecting…" | **F5** on the dashboard | "Reconnecting the screen. Nothing is lost." |
| Red message on the console after LAUNCH | **Stop attack**, launch again | "One attack at a time." |
| The card shows another station | Read it anyway, or click the right station on the map | "The card shows the latest case. Here is Clay." |
| You paused too late, Clay deep red | Explain anyway | "I was a bit late, but the card and the timeline kept everything." |
| The card closed by mistake | Click **Who caught it?** in the paused banner on the left | – |
| Shortcut line says "Not caught within 40 s" | The days are paused. If the banner says "Simulation finished": **Reset demo**, then press the key again | "The run had reached the end of the year. One more time." |
| A key does nothing | Click once on an empty part of the console, then press it again | – |
| The shortcut line says "Cancelled" | You pressed a button by hand during a shortcut. Finish by hand: **Pause days** when the catch shows | – |
| Anything else breaks | Play the backup video | "The live system is not responding. Here is the same demo, recorded on this system." |

---

## Likely questions *(short, honest answers)*

| Question                                           | Answer                                                                                                                                                                                                                                          |
| -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Is this rehearsed?                                 | Yes. These are prepared scenarios, on chosen sensors in a summer window. Each of the 7 attack presets was caught 5 times out of 5 in rehearsal. The honest overall numbers come from our evaluation: 756 attacks on three stations.             |
| What about a slower attacker?                      | "Slow drift to 15 %" on Manhattan was caught on day 11 to 18 in rehearsal, 5 of 5. A replayed week on Clay: day 1 to 4, 5 of 5. On the evaluation, steps and drifts of 12 and 15 % of the range are caught 90 and 94 % of the time.             |
| What can you not catch?                            | Attacks smaller than the natural noise of the sensor. That is our main limit.                                                                                                                                                                   |
| Why does the card not say when the attack started? | The defence is never told about the attack, so it only knows when it first noticed. Only my console knows the truth, and I read it to you.                                                                                                      |
| Why do neighbours never change trust?              | When we let them, honest stations spent more days under suspicion: clean days not green rose from 28.8 to 35.6 per station on 2024. That broke a rule we fixed before testing. They are also easier for an attacker to control than NASA POWER. |
| Could someone attack NASA POWER?                   | It is a public NASA service, not on our network, so an attacker in the field cannot change it. It is coarser than a station, which is why we compare in a calibrated way and look at lasting gaps, not one day.                                 |
| Why did Rocky Ford stay green in attack 1?         | The changed packets were rejected before storage. What we stored is still true.                                                                                                                                                                 |
| Why is Clay still red after you stopped?           | Trust falls fast and recovers slowly, on purpose.                                                                                                                                                                                               |
| Does it always give the right farm decision?       | No. Better, not perfect: days with a wrong farm decision fall from 7.1 % to 4.8 % on the evaluation. On Clay, a step gives 11 to 14 wrong farm days without SensorGuard and 0 to 1 with it.                                                     |
| What if the attacker stole the key?                | That is attack 2: a valid signature on false values. Layer 1 cannot see it; layers 2 and 3 can.                                                                                                                                                 |

---

## Timing summary

| Part | Time | Running total |
|---|---|---|
| 1 Hand-over | 0:05 | 0:05 |
| 2 Attacker console | 0:25 | 0:30 |
| 3 Dashboard | 0:30 | 1:00 |
| 4 Start the clock | 0:10 | 1:10 |
| 5 Attack 1, network | 0:40 | 1:50 |
| 6 Attack 2, hacked sensor | 1:00 | 2:50 |
| 7 Attack 3, server | 0:35 | 3:25 |
| 8 Close, during Reset | 0:35 | **4:00** |

Each attack includes about 3 to 5 s of waiting for the shortcut to pause by itself (measured on real containers).

**If you run late:** in attack 2, drop the neighbours sentence; in part 3, say only the map and the colours.
**If you run early:** add one extra from the table above, the curves first.

**Not yet done:** this script has not been timed aloud. Rehearse it once with a timer, on the real projector if you can.
