# Lifestyle API

Use a bearer JWT for all operations. Paths below start at /api/v1.
Interactive request schemas are at /docs. PUT replaces the complete editable
resource. Omitted optional fields return to their defaults.

| Method | Path | Behavior |
| --- | --- | --- |
| GET, PUT | /profile | Read or upsert occupation, timezone, preferred_language and optional description. Name and email come from the account. |
| GET, PUT | /preferences | Read safe defaults or save preferences. |
| GET, POST | /routines | List or create weekly routines. |
| GET, PUT, DELETE | /routines/{weekday} | Read, replace or remove a routine. The body weekday must match the path. |
| GET, POST | /commitments | List or create commitments. |
| GET, PUT, DELETE | /commitments/{item_id} | Read, replace or remove one commitment. |
| GET | /availability?date=YYYY-MM-DD | Calculate windows and total_minutes in the profile timezone. |
| GET | /onboarding/progress | Read completed and missing. |
| POST | /onboarding/complete | Confirm completion once profile, preferences and at least one routine are saved. |

A missing profile or inaccessible item returns 404. Duplicate weekdays return
409. Invalid data or incomplete onboarding returns 422. Successful collection
POST requests return 201 and successful deletions return 204. Deleting the last
routine clears completion. No fixed commitment is required.

## Local time conventions

Weekdays run from Monday (0) through Sunday (6). Times are local HH:MM with no
offset. An earlier end crosses midnight. Equal endpoints are invalid. Intervals
include the start and exclude the end. Waking periods cannot overlap across
weekdays. Sleep is the gap between waking periods. Unconfigured days provide
no extra capacity beyond overnight carryover.

Example Monday routine

```json
{
  "weekday": 0,
  "wake_time": "07:00",
  "sleep_time": "23:00",
  "intervals": [
    {"kind":"breakfast","start":"07:30","end":"08:00"},
    {"kind":"lunch","start":"12:00","end":"13:00"}
  ]
}
```

Intervals must fit within waking hours and cannot overlap each other.
Work, college, breakfast, lunch, dinner, exercise, leisure and rest block time.
Use the lowercase kind productive to restrict that routine to specific focus
windows. Global preferred_hours accepts a list of start/end pairs. When both
preferences are set, only their intersection is eligible.

For commitments send title, category, start_time, end_time, optional description
and exactly one of weekday (weekly) or on_date (one-time, YYYY-MM-DD).
Commitments can overlap. Each blocked minute is counted only once.

For Monday 2026-12-21 in Asia/Kolkata, apply preferred hours 09:00-17:00,
weekly class 10:00-12:00 and one-time meeting 11:00-14:00 to the example.
The class, meeting and lunch block 10:00-14:00 together. Available windows
are 09:00-10:00 and 14:00-17:00, totaling 240 minutes. Windows include UTC
offsets. Elapsed minutes account for daylight saving. These are optional
windows, with no quotas or automatic scheduling.

## Preferences and approval

PUT /preferences accepts {} to confirm defaults. Focus and break durations are
in minutes. Defaults are 25 and 5. Other keys include distractions, notifications
(a map of event names to booleans), motivation_style, preferred_hours, autonomy
and require_approval. Language is stored in the profile only. Default autonomy
is manual with approval required. Only internal autonomy permits disabling
approval for ordinary internal actions. Future execution tools must consult
Preferences.needs_approval before acting. External and sensitive actions always
require explicit approval.
