# Availability Booking

A host availability and guest booking app built with Django REST Framework, SQLite, React, and Vite.

## Requirements

- Python 3.12 or newer
- Node.js 20.19 or newer, or 22.12 or newer
- Git

## Windows setup

Run the clone commands from the folder where you want the project. Then continue from the clone's root. `py` uses the installed Python selected by the Windows launcher; confirm its version is 3.12 or newer.

```powershell
git clone https://github.com/EZ4ME4805/meeting-scheduler.git availability-booking
Set-Location availability-booking
py --version
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location backend
..\.venv\Scripts\python.exe manage.py check
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py test
..\.venv\Scripts\python.exe manage.py runserver
```

Keep the backend running. Open a second PowerShell window in the clone root and start Vite:

```powershell
Set-Location frontend
node --version
npm.cmd ci
npm.cmd run dev
```

`npm.cmd` runs npm's Windows command shim directly, including when PowerShell blocks the `npm` script. Open the Vite URL shown in the terminal. Vite proxies `/api` requests to Django at `http://127.0.0.1:8000`.

### macOS and Linux (not tested)

The equivalent commands should work with Python 3.12+ and Node 20.19+ (or 22.12+), but this setup has not been tested on macOS or Linux.

```sh
git clone https://github.com/EZ4ME4805/meeting-scheduler.git availability-booking
cd availability-booking
python3 --version
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
cd backend
python manage.py check
python manage.py migrate
python manage.py test
python manage.py runserver
```

In another terminal, from the clone's `frontend` directory, run `npm ci` and `npm run dev`.

## Pages and API

- `/` creates a host, with a required name, email, time zone, meeting duration, and at least one weekly availability range. The availability info icon explains that hours repeat weekly and guests can book within 14 days. The Dashboard button always asks for an email. If it matches the host created in this browser, it opens that host's token-protected dashboard; if it matches a guest booking saved in this browser, it shows only that guest's local meetings. Otherwise it shows that no meetings were found. The Host created screen and authorized host dashboard can open a Gmail compose draft with a guest address and booking link.
- `/book/<slug>` is the public guest page. It shows host name and duration, detects the browser time zone, lets the guest change it, groups slots by date in that zone, and displays upcoming "My meetings" saved by this browser.
- `/manage/<slug>` is the host dashboard. It edits weekly availability and meeting duration, adds or removes date-specific busy times in the host's time zone, and shows upcoming meetings grouped by date with guest details, start/end times, and duration. Adding a busy time warns about overlapping existing bookings; those bookings stay in place.
- `POST /api/hosts/` creates a host. Its JSON includes `name`, `email`, `timezone`, `duration_minutes`, and optional `availability` entries with `day_of_week`, `start_time`, and `end_time`. The response includes a one-time `manage_token` and omits the host email.
- `GET /api/hosts/<slug>/` returns public host details and omits the host email.
- `PATCH /api/hosts/<slug>/` updates host details and requires the `X-Manage-Token` request header. Its response also omits the host email.
- `GET` and `PUT /api/hosts/<slug>/availability/` read or replace weekly rules and require `X-Manage-Token`.
- `GET` and `POST /api/hosts/<slug>/busy-times/` list or add date-specific host-local busy times, and `DELETE /api/hosts/<slug>/busy-times/<id>/` removes one. All require `X-Manage-Token`.
- `GET /api/hosts/<slug>/slots/?timezone=<IANA-zone>` returns public future slots in UTC. The time zone parameter controls the guest's 14-day date window; it defaults to the host's zone.
- `POST /api/hosts/<slug>/bookings/?timezone=<IANA-zone>` accepts `start_time_utc`, `guest_name`, and `guest_email`. The start must include a UTC offset and still be a generated available slot. A stale, past, or overlapping slot returns 409.
- `GET /api/hosts/<slug>/bookings/` lists bookings, including guest emails, and requires `X-Manage-Token`. Public responses never include guest emails.

## Main decisions

- Booking start and end timestamps are stored as UTC. Weekly availability is stored as local weekday and time rules in the host's IANA time zone.
- Slot generation accepts `now` as an argument. It generates host-local dates with a two-day buffer on both sides of the guest's 14-day window, then filters slots to that window and removes past or booked slots.
- Nonexistent spring-forward local times are detected by a UTC round trip and skipped. Repeated fall-back times use the first occurrence (`fold=0`).
- Booking requests are checked against the same slot generator used by the public slots endpoint. The check and insert run in one SQLite `IMMEDIATE` transaction. Booking start and end times are checked for interval overlap, and a database uniqueness constraint also rejects duplicate host/start pairs.
- Date-specific busy times are stored as host-local dates and times, converted to UTC for slot overlap checks, and never cancel bookings that were already made.
- The manage token is returned only when a host is created and stored as a password hash. Manage endpoints read it from the `X-Manage-Token` header.
- Vite proxies `/api` during development, so the frontend does not need a CORS package.

## Known limitations

- The app does not send email itself. "Send with Gmail" opens a draft with the guest address and booking link; the host reviews it and presses Send.
- "Email token to myself" opens a Gmail draft with the dashboard link and manage token. The token is included in the Gmail compose URL, so keep that URL private. The host must press Send; the app does not send or store email.
- The development booking link uses localhost, which works only on the computer running the app. To invite someone on another computer, the app needs a network accessible or deployed address instead of localhost.
- Guest "My meetings" uses this browser's local storage. It is not synced across browsers or devices, and there is no email-based booking lookup. Anyone using the same browser profile can see its locally saved meetings.
- Guests cannot cancel or reschedule bookings.
- A lost manage token cannot be recovered; it is stored as a hash and shown only once.
- Anyone can create a host. Host creation does not require an account or other authentication.
- This is a local development setup. Django generates a local secret key at startup unless `DJANGO_SECRET_KEY` is set. The Django development server and SQLite database are not configured for production or multiple application servers.
- The frontend and backend run as separate development servers. Production serving and deployment are not configured.

## AI tools and learning resources

- OpenAI Codex: planned the project and wrote the code, tests, and most of the README; added the weekly availability info icon, host dashboard meeting list, browser-local guest "My meetings", email-checked Dashboard button, Gmail booking and host-token drafts, and date-specific busy times with tests.
- Claude: reviewed the prompt and plan, found problems, guided setup and testing, explained the design, suggested the Gmail draft approach, and helped edit the README.
- Templates or tutorials used: none.
