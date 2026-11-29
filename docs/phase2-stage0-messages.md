# Stage 0 messages, ready to send

Nothing here has been sent. Fill in the `[brackets]`, then send each message yourself.

---

## 1. To the team (today)

> Hi team, Phase 2 starts today. The full plan is in `docs/full plan for phase 2.md`, and the architecture is in `docs/phase2-live-demo-architecture.pdf`.
>
> Before our meeting, please:
> 1. Read sections 1 and 2 of the architecture PDF (5 minutes).
> 2. Read section 1 of the plan and choose the role you want.
> 3. Install Docker Desktop, then run `docker run hello-world`.
> 4. Pull the repository, then run `.venv\Scripts\python -m pytest`. You should see 164 tests pass.
>
> In the meeting we decide: who takes each role, who presents, who controls the laptop, and who owns the server account.
>
> Meeting: [day and time], on [place or link].
> Our first goal, by Friday 27 November: start a container and see its station turn green on the dashboard.

---

## 2. To the TSYP14 organizers (today)

**Subject:** Track 2 finalist team: questions about Phase 2

> Hello,
>
> We are the [team code or name] team, a Track 2 finalist from [student branch]. Could you please confirm the following points for Phase 2?
>
> **Logistics**
> 1. What are the date, time and place of the final and of our pitch?
> 2. Is the live demonstration inside the 7-minute pitch, or does it have separate time?
> 3. How do we submit the final work by 11 December (GitHub link, zip, slides, video)?
> 4. Will a projector, a stable internet connection and power be available for the demo?
>
> **Held-out test**
> 5. Will the jury give us a station file, or only coordinates and dates?
> 6. Will we receive clean history for the hidden site before the attacked interval? If so, how long?
> 7. Will we have internet access during the test, to reach NASA POWER and Copernicus?
> 8. Which variables can be attacked?
> 9. Is the 12 % or 15 % measured relative to the value, the variable's range, or its standard deviation?
> 10. Over how many samples does the drift reach 15 %, and where are the seven replayed samples copied from?
>
> **Scoring**
> 11. Are detection and false alarms counted per sample or per attack episode?
> 12. How is Sentinel-2 expected to be used, and may we use public mirrors of the same L2A product?
>
> Thank you very much,
> [your name], for the [team] team

If there is no answer by Thursday 26 November, send one short reminder.

---

## 3. To the university datacenter (today)

**Subject:** VM request for the TSYP14 Phase 2 project

> Hello,
>
> For our TSYP14 Phase 2 project we would like to use two VMs from the university datacenter, until the end of the event on [date]:
>
> - **VM 1 (sensors):** 2 vCPU, 4 GB RAM, 40 GB disk
> - **VM 2 (base station and dashboard):** 4 vCPU, 8 GB RAM, 60 GB disk
> - Ubuntu 24.04 LTS, with root access so we can install Docker
> - A private network between the two VMs, and outbound internet access
>
> Could you also tell us:
> 1. Can VM 2 have a public IP with ports 80 and 443 open, so the jury can open our dashboard from their phones outside the campus?
> 2. Can we connect by SSH from outside the university?
> 3. Will someone be reachable on the day of the event if there is a problem?
>
> Our demo simulates cyberattacks (changed packets, replayed packets), but only between our own containers on these two VMs. We are telling you in advance so your security monitoring does not treat it as a real incident.
>
> Thank you,
> [your name], [student branch]

The VM sizes are an estimate, because the system is not built yet. We decide on **Monday 30 November** whether the demo runs here or on Vultr.

---

## 4. To the Kansas Mesonet (today, important)

**To:** kansas-wdl@k-state.edu
**Subject:** Permission request: student competition use of Kansas Mesonet data

**Why we must send this:** the [Kansas Mesonet Data Usage Policy](https://mesonet.k-state.edu/about/usage) says data is free for public use, but automated data ingesting without written consent is prohibited. Our scripts already used `ksmesopy`, so we should tell them and ask.

> Hello,
>
> We are a team of university students in Tunisia taking part in the IEEE TSYP14 technical challenge. Our non-commercial project, SensorGuard, detects falsified readings from agricultural weather stations.
>
> We have only now read your Data Usage Policy, and we want to follow it. For our project we already downloaded daily data for 14 Kansas Mesonet stations, for 2021 to 2024, using the `ksmesopy` Python package. It was a one-time download, stored locally. Daily data for Manhattan is also in our private GitHub repository.
>
> Could you please tell us:
> 1. May we keep and use this data for the competition, with full citation?
> 2. May we download 2025 daily data for five stations (Manhattan, Rocky Ford, Ashland Bottoms, Rock Springs, Clay) with the same package? If not, we can download it by hand from your website.
> 3. May we replay this data in a live demonstration, and include it in the code package given to the competition jury?
> 4. Is this the citation you would like?
>    *Kansas Mesonet, 2026: Kansas Mesonet Historical Data. Accessed [date], http://mesonet.k-state.edu/weather/historical*
>
> We will follow your answer. Thank you for making this data available.
>
> [your name], [university], on behalf of the SensorGuard team

**Until they answer:** run no more scripted Kansas downloads. If there is no answer by **Wednesday 25 November**, a team member downloads the five 2025 files **by hand** from the website.
