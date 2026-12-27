# Bright Path: clash-proof booking

Book, move and cancel tutoring lessons on one screen that shows today. A booking that would put a student, tutor or room in two places at once is refused, and the lesson in the way is highlighted.

**Try it live:** https://brightpath-class-booking.vercel.app (the API on its own: https://brightpath-class-booking-api.vercel.app/docs). Both are on Vercel. There is no login, and anything you book there is saved, so the data may differ from a fresh seed.

![The schedule for today](docs/today.png)

The reasoning is in [DECISIONS.md](DECISIONS.md). `README.txt` came with the export and describes the two CSV files.

"Now" is fixed at **Friday 6 March 2026, 08:00, Da Nang time** (`NOW` in `scheduling.py`).

## Run it

You need Python 3.10 or newer, Node 20.9 or newer, and a Postgres database. The live site uses Supabase. Any Postgres works, including one on your own machine.

```sh
cp .env.example .env    # then put your database address in it
make setup              # installs everything. Run it again if the packages change
make seed               # loads the export. This WIPES the database in .env
make dev                # runs the API and the screen, then open http://localhost:3000
```

`make` lists every command, and the `Makefile` shows the plain command behind each one. Loading the export sends everything in one message, because each round trip to a distant database is slow. With a simulated 180 ms round trip, about what London is from Vietnam, connecting took 1.3 seconds and loading took 0.2.

The API can also be tried on its own at http://localhost:8000/docs.

If the API is not on port 8000, set `API_URL` for the web app.

## What I saw

**Loading the export.** All 34 rows load. The booking rules refuse four of them, so those are kept and marked with the reason. `seed.py` lists the four, and a test puts every row through the real rules to check that list:

```
Connected in 1.28 seconds, loaded in 0.22 seconds.
Loaded 34 rows, 4 of them as imported exceptions:
  L008  Le Minh Chau already has a lesson with Le Thu in Room 3, Wed 4 March, 09:00 to 10:00.
  L027  Ngoc Anh already has 6 bookings on Fri 6 March. The limit is 6.
  L032  The centre is closed on Mondays.
  L034  Ngoc Anh is already teaching Le Minh Chau in Room 1, Tue 10 March, 09:00 to 10:00.
```

**On the screen**, in this order, from a fresh seed:

1. The page opens on Friday 6 March with 10 lessons, and does not scroll at 1366 x 768.
2. Click R4 at 19:00 and book Le Minh Chau with Pham Duc. It is refused, and the lesson in R1 at 19:00 turns red.
3. Change the start to 11:00 and book again. It is saved, and marked as a late change.
4. Click that new lesson, then "Add a student to this lesson", and add Vu Ha My. Both names are in one lesson. Adding a third student is refused.
5. Click Vu Ha My at 17:30, give a reason and cancel. It moves to the "Cancelled or moved" list, marked as a late change.
6. Go to Tuesday 10 March, where Ngoc Anh is in two rooms at 09:00. Move Tran Bao Long to Le Thu. The clash is gone and the old booking is listed as moved.

The same through the API, again from a fresh seed:

**Double booking a student.** Le Minh Chau has a lesson at 09:00 that day, so 09:30 is refused. Student 3 is Le Minh Chau after a fresh seed:

```sh
curl -i localhost:8000/bookings -H 'content-type: application/json' -d '{
  "student_id": 3, "tutor_id": "T2", "room_id": "R4",
  "starts_at": "2026-03-10T09:30", "minutes": 60}'
```
```
HTTP/1.1 409 Conflict
{"message":"Le Minh Chau already has a lesson with Ngoc Anh in Room 1, Tue 10 March, 09:00 to 10:00.",
 "clashes_with":{"booking_id":33, ...}}
```

**Fixing the clash the export left on 10 March.** T1 is in two rooms at 09:00, so give one lesson to T3. After a fresh seed, booking 34 is row L034:

```sh
curl -i localhost:8000/bookings/34/move -H 'content-type: application/json' -d '{
  "by": "centre", "reason": "T1 was in two rooms", "tutor_id": "T3"}'
```
```
HTTP/1.1 201 Created
{"id":35, "tutor_id":"T3", "room_id":"R2", "status":"booked", "moved_from":34, ...}
```

`GET /bookings?date=2026-03-10` then shows both: 34 as `moved` with `moved_to: 35`, and 35 as `booked`. The new id can differ, because a refused attempt may use one up.

**Cancelling a lesson today.** The tutor was told at 16:00 yesterday, so the change is marked:

```sh
curl -i localhost:8000/bookings/26/cancel -H 'content-type: application/json' -d '{
  "by": "family", "reason": "student is ill"}'
```
```
HTTP/1.1 200 OK
{"id":26, "status":"cancelled", "closed_by":"family", "changed_after_cutoff":true, ...}
```

## Tests

```sh
make test
```

Set `TEST_DATABASE_URL` in `.env` first, to a Postgres server on your own machine. The tests create and wipe a database called `bright_test` there. They never fall back to `DATABASE_URL`, because that may be the live database.

47 passed in about 6 seconds, with one deprecation warning from FastAPI's test client. They cover the API and the database, not the screen. They use a real Postgres, in a separate `bright_test` database. They include eight simultaneous requests for one slot (one wins), and inserts that skip the code to show the database refuses on its own.

## Where things are

| File | What it holds |
|---|---|
| `Makefile` | The commands to run everything |
| `schema.sql` | Tables, and the rules the database enforces |
| `scheduling.py` | Book, move, cancel, and the rules that live in code |
| `main.py` | The endpoints |
| `seed.py` | Loads the export, with the rows that break a rule marked |
| `database.py` | The connection |
| `web/app/page.tsx` | The screen: which day, what is selected, and saving |
| `web/app/DayGrid.tsx`, `BookingForm.tsx`, `Changes.tsx` | The day, the form, and the list of changes |
| `web/app/TutorLoad.tsx` | How full each tutor's day is |
| `web/app/theme.ts` | The accent colour and shape of the Mantine buttons and fields |
| `web/app/api.ts` | Every call from the screen to the API |
