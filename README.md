# RailRelay

**Know before you leave home which train connection you’ll miss, and what to take instead.**

Built for WinterHacks (WeMakeDevs × AWS) · [Live app](https://railrelay.amplify.app/) · [Demo video](https://youtu.be/as34bfqFO9E)


## The problem

Every December, fog across North India pushes trains hours behind schedule. If you are changing trains, you usually learn that you missed the connection at the platform, when it is already too late to plan anything. Delay information exists, but nobody does the arithmetic across *your* trains, and nobody tells you early.

RailRelay does that arithmetic. You enter your trains and stations, it reads live status, and it tells you whether each change is **Safe**, **Tight** or **Likely missed**. If you track the journey, it re-checks every 30 minutes while you travel and emails you only when something gets worse.

## Features

- **Check a journey now.** Up to 4 trains, each with a boarding and a getting-off station. Live delays are applied to every train, and each change gets a verdict.
- **Alternatives in one click.** If a change is tight or missed, see other ways to reach your destination from that station, starting from when you would really arrive.
- **See Journey.** Search any two stations. Direct trains are looked up live and saved; routes with a change use stored schedules. Results show total time, layovers and a link to IRCTC (Seat Availability switched off, needed paid api plan).
- **Email alerts for tracked journeys.** Verified by Amazon SNS’s own confirmation email. You are emailed when:
  - a connection turns tight or missed,
  - your first train will leave 30+ minutes late (and again for each further 30),
  - your last train will arrive 30+ minutes late (and again for each further 30).
  -Every alert has a one-click stop-tracking link, and connection alerts also link to alternative routes. Nothing is sent twice.  
- **Manage tracking.** A “Tracking Now” table with Stop buttons. A 6-digit emailed code proves it is you before tracking or listing trips. Maximum 3 active journeys per email; duplicates are refused.
- **Careful with travel between different stations.** If your next train leaves from another station, you enter the travel time, and it replaces the usual 10-minute change time.
- **Own data budget.** The free data plan allows 500 requests a month, so everything is cached and a hard cap guards the quota.

## How the verdict works

1. Scheduled times come from a stop-by-stop timetable in DynamoDB.
2. Live status for that journey date comes from the RailRadar API. Where a train has already passed a station the delay is *observed*. At upcoming stations RailRelay uses the larger of RailRadar’s prediction and the train’s current delay, so it errs on the side of warning you.
3. Spare time at a change = next train’s departure − your predicted arrival − change time (10 minutes, or your own travel time). Only **half** of the next train’s predicted delay is counted, because trains often recover time.
4. **Safe** is 15+ minutes spare, **Tight** is 0–14, **Likely missed** is below 0.

Trains that have not started yet only have an estimate, and the app says so.

## Architecture

```mermaid
flowchart LR
    user([Traveller]) -->|opens site| amplify["AWS Amplify Hosting<br/>React front end"]
    user -->|JSON over HTTPS| apigw["Amazon API Gateway<br/>HTTP API"]

    subgraph fn ["AWS Lambda (Python)"]
        check["check_journey"]
        trains["trains_api"]
        routes["routes_api"]
        journeys["journeys_api"]
        emails["emails_api"]
        seats["availability_api"]
        monitor["monitor"]
    end

    apigw --> check
    apigw --> trains
    apigw --> routes
    apigw --> journeys
    apigw --> emails
    apigw --> seats

    eb["Amazon EventBridge<br/>every 30 minutes"] --> monitor

    schedule[("DynamoDB<br/>train schedules")]
    tracked[("DynamoDB<br/>tracked journeys")]
    meta[("DynamoDB<br/>cache, budget, codes")]
    fn --> schedule
    fn --> tracked
    fn --> meta

    sns["Amazon SNS<br/>email topic"]
    journeys --> sns
    emails --> sns
    monitor --> sns
    sns -->|one filtered email per traveller| inbox([Traveller’s inbox])
    inbox -.->|links in the email| amplify

    fn -->|live status, schedules| rr[("RailRadar API")]
```

| AWS service | What it does in RailRelay |
|---|---|
| **Amplify Hosting** | Serves the React app and redeploys on every push to GitHub |
| **API Gateway (HTTP API)** | The public JSON API, with CORS and throttling (5 requests/second) |
| **Lambda** (7 functions) | All logic: journey checks, route search, email and session handling, and the scheduled monitor |
| **DynamoDB** (3 tables) | Train schedules, tracked journeys (auto-expire), and a small table for caches, the request budget, codes and sessions |
| **EventBridge** | Wakes the monitor every 30 minutes |
| **SNS** | Subscription confirmation and the alert emails. Each subscription has a filter, so each person only receives their own alerts |
| **CloudFormation / SAM** | The entire backend is one `template.yaml`, deployed with one command |
| **IAM, CloudWatch** | Least-privilege policy per function, and logs for debugging |

(Figure generated with the help of Claude)


![RailRelay architecture](assets/archiDiagram.drawio(1).png)
(Diagram made in Diagrams.net)

## Stack

React + Vite · Python 3.14 · AWS SAM · pytest (100+ tests) · RailRadar API for train data

## Try it

1. Open the [live app](https://railrelay.amplify.app/). On **Track**, enter train `12034` NDLS → CNB and add train `12424` CNB → PRYJ. The date should be a day when both run (12034 does not run on Sundays).
2. Press **Check now**. The change at Kanpur is tight even when both trains are on time.
3. Press **See alternate journey options**.
4. To get alerts, press **Verify** and confirm the AWS email, then **Track this journey** and enter the emailed code.

No setup is needed: trains are loaded and saved the first time anyone asks for them.

## Run it yourself

```bash
# backend
pip install -r requirements-dev.txt
python -m pytest backend/tests
sam build
sam deploy --guided --parameter-overrides RailRadarApiKey=YOUR_KEY MonitorState=ENABLED AppUrl=YOUR_FRONTEND_URL

# frontend
cd frontend
npm install
echo VITE_API_URL=YOUR_API_BASE_URL > .env.local
npm run dev
```

Needs an AWS account, the SAM CLI, and a RailRadar API key (the free plan works).

## Design decisions

- **Plain, tested logic, no guessing.** Delays, verdicts and alerts are deterministic Python with unit tests. No language model touches the numbers.
- **Read-through cache.** A train is fetched from the data API once, converted to stop records and stored. Later requests cost nothing.
- **Alerts only when things get worse.** Each journey stores what you were last told, so you are not emailed twice for the same situation.
- **Proof of ownership without accounts.** SNS confirmation verifies the address, and an emailed 6-digit code (hashed, 10 minutes, 5 tries) opens a 2-hour session. Alert emails carry a secret stop link that needs no code.
- **A budget guard.** Every outgoing data request is counted atomically in DynamoDB, with a monthly cap below the free quota.

## Known limits

- Delay figures  and live status come from RailRadar.
- Routes with a change only use trains already stored (else would need a good number of api reqs). Direct trains are found live for any pair of stations.
- Live seat counts are built but switched off, because the data provider requires a paid plan. Each journey links to IRCTC instead.
- Alerts are email only, sent from SNS (“AWS Notifications” infrastructure). A trip tracked from one browser can be managed from another only through the emailed code.
- The change time is fixed at 10 minutes (or your own number for different stations). It does not re-plan after a missed connection.
- Tracking is limited to 3 journeys per email for now and runs every 30 minutes.

## Improvements

1. **Own delay prediction.** Use each train’s historical delay at every station plus today’s observed delay, to flag risk days ahead (“this train usually runs 25 minutes late at Kanpur”) and to check our estimates against what happened.
2. **Hinglish and Hindi alerts**, and delivery on WhatsApp or SMS.
3. **Changes anywhere in India.** A scheduled job builds a compact timetable snapshot in S3, so route search runs in memory with live delays layered on top, and supports two changes.
4. **Live seat counts and fares** (built behind a flag; needs a paid data plan).
5. **Rest and stay suggestions** for long waits, with a wake-up alert before the next train.
6. **Re-plan automatically** once a connection is missed.
7. **Production hardening:** Amazon SES for branded email, Cognito accounts instead of emailed codes, Secrets Manager for the API key, a custom domain.

## Repository

```
backend/
  common/         shared logic: delays, connections, alerts, route search, API client
  *_api/, check_journey/   one Lambda per endpoint
  monitor/        the scheduled alert checker
  tests/
frontend/         React app (Vite)
scripts/          data and debugging helpers
template.yaml     all AWS infrastructure (SAM)
```

## Credits

Train data by the [RailRadar](https://railradar.in) API. Built on AWS for WinterHacks by WeMakeDevs. Planning done with help from an AI assistant (Claude); the author coded, ran, tested and deployed everything