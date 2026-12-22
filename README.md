# GoldenRoute: ready, not just near

Decision-support prototype for **PS-01 Golden-Hour Ambulance Routing and Hospital Pre-Alert (Mumbai)**. It ranks hospitals by
**Expected Time-to-Treatment** `ETT = ETA + (1 - P_ready) x T_redirect + T_door`, pre-alerts the receiving team, and offers a one-tap
SWITCH if a hospital stops being ready. **All hospital capability, readiness, traffic and ambulance data is SIMULATED.** Decision support only.

## Quick start (3 commands)
```bash
./run.sh            # Windows: run.bat   (creates venv, installs, builds UI, serves http://localhost:8000)
make test           # pytest (backend) + vitest (frontend)   (no make? see "Tests" below)
./run.sh dev        # optional: Vite on :5173 (proxy /api, /ws) + Uvicorn --reload
```
Open http://localhost:8000 (role picker). API docs: `/docs`. WebSocket: `/ws?role=&id=`. `make seed` resets the DB.
Works offline after install (OSRM and map tiles are optional and fail gracefully; a real-OSRM route cache for every demo start x hospital ships in `backend/data/routes_cache/`).

## Live data (all optional, all fall back offline)
| Feed | What it does | Key? |
|---|---|---|
| Open-Meteo weather (REAL) | Demo control > "Use real Mumbai weather" turns live rain into the monsoon level | none |
| OpenStreetMap hospitals (REAL) | Control room > "Show real hospitals" draws ~1,480 named hospitals; Demo control compares our 15 demo hospitals with OSM | none |
| OpenStreetMap place names (REAL) | Crew header shows "Ghatkopar East" instead of "Last known position" (Nominatim, cached, 1 request/second, generic User-Agent) | none |
| TomTom live traffic (REAL) | Demo control > "Use live traffic": a citywide congestion factor (4 probe corridors, cached 5 min) replaces the rush-hour table | free key: copy `.env.example` to `.env` and paste it after `GR_TOMTOM_KEY=` |
| OSRM roads (REAL) | Route geometry and durations (pre-cached for the demo start points) | none |

Shipped caches work with zero internet: `backend/data/osm_hospitals.json`, `geocode_cache.json`, `routes_cache/`. Refresh them online with
`python scripts/build_osm_cache.py` (about a minute) and `python scripts/build_route_cache.py --force`.
Coordinate check finding: 7 of 15 demo hospitals match a same-name real hospital within 500 m, 5 are 0.6-1.3 km away (Rajawadi, Cooper, Bhabha, Jupiter, Apollo), 3 could not be matched by name (KEM, Fortis Mulund, Breach Candy). We did not move them (route cache and scenarios depend on them); fix `hospitals.json`, then rebuild the route cache.

## Tests
`cd backend && ../.venv/Scripts/python -m pytest -q tests` (Linux/macOS: `.venv/bin/python`), and `cd frontend && npx vitest run`.
| PRD test | Where |
|---|---|
| T1 chest pain Ghatkopar | `test_matching.py::test_T1_*`, `test_api.py::test_scenario_T1_via_api` |
| T2 CT off | `test_matching.py::test_T2_*` |
| T3 Tier A feed silent 30 min | `test_readiness.py::test_T3_*` |
| T4 decline -> suggestion -> SWITCH | `test_redirect.py`, `test_api.py::test_end_to_end_flow_T4_T6_T7` |
| T5 monsoon 3 | `test_eta.py::test_T5_*`, `test_flood_exclusion_*` |
| T6 outage + queue, no duplicates | duplicate `event_id` in `test_api.py`; client side `offlineQueue.test.ts`; manual checklist M5 |
| T7 / T8 privacy | `test_privacy.py`, `test_api.py` |
| T9 impact simulator | `test_impact.py` |
| T10 latency | `test_matching.py::test_matching_latency`, `test_api.py::test_T10_*` (tile-to-recommendation under 1 s is a manual check, M1) |

## Architecture (prototype mapping to PRD nodes)
| PRD node | Prototype |
|---|---|
| N1 Crew PWA | `frontend/src/pages/Crew.tsx`, `pages/crew/*`, `lib/offlineQueue.ts`, `lib/idb.ts`, vite-plugin-pwa service worker |
| N2 Dispatcher / N3 Hospital / N4 Family / N5 Admin | `pages/Dispatch.tsx`, `Hospital.tsx`, `Track.tsx`, `Admin.tsx` |
| N6 CDN+WAF, N7 gateway (RBAC/auth) | FastAPI static mount + role picker (replaces OIDC); structured errors, validation in `main.py`, `schemas.py` |
| N8 Realtime gateway | `app/ws.py` (rooms `case:{id}`, `hospital:{id}`, `dispatch`, `admin`) |
| N9 Case Service | `services/cases.py` (state machine, idempotent events) |
| N10 Matching Engine | `services/matching.py`, `explain.py`, glue in `recommend.py` |
| N11 Routing and ETA | `services/routing.py` (cache > OSRM > estimated), `eta.py`, `geo.py` (flood zones, corridors) |
| N12 Readiness ingestion | `services/readiness.py` (tiers, decay), `simulator.py` + `sim_runner.py` (ground truth vs belief), `hospital_ops.py` (Tier-B taps) |
| N13 Pre-alert | `cases.py` + `privacy.build_hospital_view`, 60 s ack scan |
| N14 Redirect orchestrator | `services/redirect.py` + `cases.evaluate_redirect` |
| N15 Privacy and audit | `services/privacy.py`, `audit_log` table, purge job |
| N16 City Pack | `backend/data/*.json` (hospitals, flood zones, congestion, demo points) |
| N17 Event bus / N18 Redis | in-process hub + in-memory route cache |
| N19 PostgreSQL / N20 Timescale | SQLite (`backend/data/goldenroute.db`) |
| N21 WORM audit, N22-N25, N27-N29 | not built (future work); simulated feeds stand in for N22-N24 |
| N26 OSM + OSRM | public OSRM with local cache and heuristic fallback |
| N30 Platform | optional `Dockerfile`, `ruff`/`eslint` config |

### PRD requirement map (R1 to R12)
R1 `matching.py` case-specific hard filters + ETT | R2 `readiness.py` tiers A/B/C, decay, PREDICTED badge | R3 `eta.py`, `geo.py`, flood zones, monsoon 0-3 |
R4 `cases.py` pre-alert payload, 30 s / >60 s drift / T-5 updates | R5 `redirect.py`, standby soft-hold, SWITCH | R6 `privacy.py`, purge, token family view, audit |
R7 offline PWA + outbox (`offlineQueue.ts`, `outbox.ts`) | R8 non-blocking UI, banner, override-with-reason | R9 `backend/data` City Pack, city-agnostic engine |
R10 SIMULATED badges + data register below | R11 five role screens | R12 deck outline is outside this repo (PPT not part of the prototype).

## Assumptions and Decisions
1. **Per-resource prior.** Tier-C prior (0.45-0.75 by type/hour) is the hospital-level prior; staffing/equipment resources use `prior ** 0.5`, beds use the prior itself, so a 2-resource case has `P = prior`. Structural capability absent (e.g. no cath lab) gives P = 0 and a hard exclusion.
2. **Relaxation ladder.** PRD step "drop soft resources" has no filtering effect in this model (soft resources only tie-break), so step 1 relaxes the reachability/window filters instead (route-risk hospitals allowed, flagged). Step 2 lowers P to 0.15 (confidence Low, verify by phone). Step 3 is the nearest ER-capable hospital, STABILISE FIRST. Fillers for options 2 and 3 come from steps 1-2 only.
3. **Congestion gap** 08:00-08:30 is unspecified in the PRD: set to 1.65. Corridor boost applies when congestion >= 1.6 to the fraction of the route inside a 600 m buffer of approximate corridor centre-lines (simulated).
4. **Level 3 monsoon** closes **all** six flood zones (Kurla and Hindmata included). KEM sits inside the Hindmata circle, so it shows ROUTE RISK in level 3.
5. **ETT ranking tie window** 2 min: higher P, then more soft resources, then lower ETA. `T_redirect` uses the nearest other *eligible* hospital (heuristic hospital-to-hospital ETA).
6. **Mid-route ETA** follows progress along the cached route of the chosen recommendation (consistent with what the crew saw); off-route falls back to a fresh estimate.
7. **ETT-based redirect** (>4 min hysteresis) is evaluated when admin conditions change (monsoon/hour) and only if the crew chose the top pick; decline and "no longer ready" triggers act immediately. GPS pings alone never raise an ETT banner (their re-rank would use heuristic routes and flip-flop).
8. **Staff taps** (`PATCH /api/hospitals/{id}/readiness`) update belief and hidden ground truth and stamp Tier B. Dispatcher "Confirmed by phone" does the same from current truth.
9. **Outcome learning**: ACCEPT +0.03, DECLINE or arrival rejection -0.03 on the hospital prior adjustment (effective prior clamped to [0.2, 0.9]).
10. **Simulated clock**: ages are real minutes; `speed_x` accelerates ambulance movement and Tier-B refresh cadence.
11. **Impact simulator** uses the heuristic ETA (no route geometry, no flood circles) and a deterministic world generated from the seed (truth random-walk warm-up, then per-tier belief staleness). `source=live` uses the current DB state instead.
12. **Case lifecycle**: ARRIVED is terminal for the crew; purge sets CLOSED. Scenario presets close open cases (idempotent reset).
13. **Tokens**: family token expires 6 h after arrival; the demo link endpoint `/api/demo/family-link` (DEMO_MODE) exposes the latest token for the role picker only.
14. **Service worker** uses vite-plugin-pwa `generateSW` (no custom `sw.ts`). Runtime cache: `GET /api/hospitals`, `GET /api/cases/{id}`, OSM tiles. The route itself is stored in IndexedDB.
15. **Outage simulation**: the crew client blocks its own data fetches when `network_outage` is on; only the control-plane probe `GET /api/sim/config` bypasses the block so it can learn when service is restored.

## Data register (REAL vs SIMULATED)
| Data | Status |
|---|---|
| Road geometry and durations | REAL (OSM via public OSRM, pre-cached); pairs that fail show ESTIMATED |
| Hospital names, areas, approximate coordinates | REAL (approximate, verify in OSM) |
| Hospital capabilities (cath, CT, trauma, OB/NICU) | SIMULATED / indicative |
| ICU beds, ventilators, specialists, blood | SIMULATED |
| Traffic congestion and corridors | SIMULATED model |
| Flood zones (400 m circles) | SIMULATED, approximate |
| Ambulance positions, calls, outcomes | SIMULATED |

## 4-minute demo script (PRD 14.3)
1. Admin: strategy = Nearest-first; scenario **1** (chest pain Ghatkopar, 09:00): crew **Heart attack** sends the nearest (Rajawadi, no cath lab). Switch strategy to GoldenRoute.
2. Crew (AMB-01 selected): tap **Heart attack**: one hospital, one-line reason (closer hospitals have no cath lab); tap **GO**.
3. Hospital screen (the chosen hospital): the pre-alert card with countdown; **ACCEPT**. Open the family link from the role picker.
4. Scenario **2** (stroke, AMB-02): crew Stroke + GO; Admin "Divert crew's hospital": the amber banner appears; tap **SWITCH**; new hospital is pre-alerted, the old alert is cancelled.
5. Scenario **3**: monsoon 3 at Kurla: recommendations avoid closed zones or show ROUTE RISK.
6. Scenario **4**: network outage: crew shows OFFLINE, countdown continues, pings queue. Restore: SYNCING then ONLINE, no duplicates.
7. Scenario **5** / "Run Impact Simulator": show the table. Close with City Pack and privacy (family view = 3 fields).

## Manual UI test checklist
- [ ] M1 Crew: tile tap -> skeleton -> recommendation in under 1 s; GO is the only primary button; zero keystrokes; 360x800 layout.
- [ ] M2 Other options sheet swaps the card and never starts navigation.
- [ ] M3 Long-press header 1 s opens demo start points; choosing Kurla changes the recommendation.
- [ ] M4 Language toggle EN/हिं/मरा changes crew labels.
- [ ] M5 Outage: scenario 4, press GO; chip shows OFFLINE route cached; ETA countdown keeps running; turn outage off: SYNCING then ONLINE; Admin event log shows no duplicated `case.closed`/location events.
- [ ] M6 Decline: hospital CAN'T TAKE + reason; crew banner within 2 s; SWITCH works.
- [ ] M7 Hospital steppers/toggles update the dispatcher board; "last updated" resets.
- [ ] M8 Dispatcher override requires a reason chip; "Call to confirm" on PREDICTED hospitals.
- [ ] M9 Family page shows only hospital, ETA, status and auto-refreshes.
- [ ] M10 Every screen shows SIMULATED DATA; crew and dispatcher show the decision-support banner.
- [ ] M11 Kill the backend: screens show calm error chips, no raw traces, no endless spinners.

## Screenshots checklist (8 for the PPT)
1 Role picker | 2 Crew C1 tiles | 3 Crew C2 recommendation with reason | 4 Crew C3 map with redirect banner | 5 Hospital incoming alert + readiness panel | 6 Dispatcher board | 7 Admin simulator with impact table | 8 Family tracker.

## Known limitations
- The UI was type-checked, linted, built and unit-tested, but **not exercised in a browser during the build session** (the automation browser could not reach the local server). Run the manual checklist.
- Impact simulator (seed 42, 100 cases, measured): redirect rate falls (0.34 to 0.16 at a random hour; 0.27 to 0.08 at 18:30, monsoon 2), but **mean time-to-treatment is slightly worse** for GoldenRoute (+1.8 / +2.0 min) because it often picks a farther, more reliably ready hospital. p90 is mixed. Reported as measured; parameters were not tuned.
- Offline-created cases (no cached server case) are created on reconnect; a lost response could create a duplicate case (create is not idempotent).
- Heuristic routes from arbitrary positions are marked ESTIMATED; only the demo start points have real cached routes. Live OSRM is used when reachable.
- No real auth, TLS, or encryption at rest. Clinical thresholds are indicative only.
