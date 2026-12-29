# Availability Booking

A small appointment booking app built with Django REST Framework, SQLite, React, and Vite.

## Windows setup

Run these commands from the project root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Set-Location backend
python manage.py check
python manage.py migrate
python manage.py runserver
```

In a second PowerShell window, from the project root:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the Vite URL printed by `npm run dev`. The API and booking pages will be added in later steps.

## Main decisions

- Booking timestamps will be stored in UTC. The host's time zone is used to generate local availability slots, and the guest's selected time zone is used for display.
- Slot generation will use an explicit `now` value, generate with a one-day buffer on both sides of the guest's 14-day window, then filter to that window.
- Slots that do not exist during a daylight-saving transition will be skipped. Repeated local times will use their first occurrence.
- Booking creation will validate that the requested start is a current available slot and is not in the past. The check and insert will run in one SQLite `IMMEDIATE` transaction, with start and end timestamps checked for overlap.
- Host management uses a secret token. Public endpoints will not return guest email addresses; booking lists require the host token.

## Known limitations

- This is a local development setup. The development secret key, server, and SQLite database are not configured for production hosting or multiple application servers.
- A host manage token is a bearer secret; anyone who obtains it can use host-only endpoints.
- The frontend and API are started separately during development. Production serving and deployment are outside this project setup.

## AI and learning resources

- AI tools used: OpenAI Codex, for project implementation and documentation.
- Templates or tutorials used: none.
