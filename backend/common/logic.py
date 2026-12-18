from datetime import date, datetime, timedelta, timezone

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
BUFFER_MIN = 10  # time needed to change trains, platforms change etc
IST = timezone(timedelta(hours=5, minutes=30)) #we need timedelta of 5 hours and 30 minutes to convert the UTC timestamp to IST

def at(origin_date: date, hhmm: str, day_offset: int) -> datetime: #->datetime means the function returns a datetime object
    h, m = map(int, hhmm.split(":"))
    return (datetime.combine(origin_date, datetime.min.time())
            + timedelta(days=int(day_offset), hours=h, minutes=m))        
#datetimemin.time() is 00:00:00

def runs_on(run_days: list, origin_date: date) -> bool:
    return DAYS[origin_date.weekday()] in run_days


def origin_date_for(boarding_date: date, boarding_stop: dict) -> date:
    # the date the train started its journey, given when you board it
    return boarding_date - timedelta(days=int(boarding_stop["departureDayOffset"]))


def find_stop(stops: list, station_code: str):
    for s in stops:
        if s.get("stationCode") == station_code:
            return s
    return None


def scheduled_arrival(stops: list, station_code: str, origin_date: date) -> datetime:
    s = find_stop(stops, station_code)
    return at(origin_date, s["arrival"], s["arrivalDayOffset"])


def scheduled_departure(stops: list, station_code: str, origin_date: date) -> datetime:
    s = find_stop(stops, station_code)
    return at(origin_date, s["departure"], s["departureDayOffset"])


def predict_arrival(scheduled: datetime, current_delay_min: float,
                    extra_per_stop_min: float = 0.0, stops_left: int = 0):
    delay = max(float(current_delay_min) + float(extra_per_stop_min) * stops_left, 0)
    return scheduled + timedelta(minutes=delay), delay


def connection_status(predicted_arrival: datetime, next_departure: datetime,
                      buffer_min: int = BUFFER_MIN):
    slack = (next_departure - predicted_arrival).total_seconds() / 60 - buffer_min
    if slack < 0:
        return "missed", slack
    if slack < 15:
        return "tight", slack
    return "safe", slack


def parse_ist(s: str) -> datetime:
    # ISO timestamp from the API -> plain IST datetime (same style as at())
    return datetime.fromisoformat(s).astimezone(IST).replace(tzinfo=None)


def live_delay_at(live: dict, station_code: str) -> dict:
    d = live["data"]
    info = {
        "status": d.get("status"),
        "current_delay": d.get("delayMinutes"),
        "updated": d.get("lastUpdatedAt"),
        "station_state": None,
        "station_delay": None,
        "provenance": None,
    }
    for stop in d.get("route", []):
        if stop.get("stationCode") == station_code:
            info["station_state"] = stop.get("status")
            info["station_delay"] = stop.get("delayArrival")
            info["provenance"] = stop.get("provenance")
            break
    return info


def expected_delay(info: dict) -> float:
    if info["provenance"] == "observed" and info["station_delay"] is not None:
        return max(info["station_delay"], 0)
    options = [x for x in (info["station_delay"], info["current_delay"]) if x is not None]
    return max(max(options), 0) if options else 0
