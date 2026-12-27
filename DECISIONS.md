# Decisions

**In short:** I am building clash-proof booking: book, move and cancel a lesson, with double bookings refused. Tutors hearing about changes too late is the next problem, and this does not fix it.

"Today" in this tool is **Friday 6 March 2026, 08:00, Da Nang time**, not the real clock.

## 1. Reading the situation

Two problems sit behind the complaints: **the schedule can be wrong**, and **people hear about changes too late**.

### Questions for Bright Path, most important first

| Question | How the answer changes the build |
|---|---|
| Mai puts two students with one tutor in exam season, at half price. Is that Bright Path's policy, or her own workaround? | If it is only a workaround and should stop, every lesson goes back to one student. I assumed it is policy, and that two is the most a lesson can hold. |
| What exactly is a booking? Is it one slot, in one room, with one tutor and one student? | Decides what the tool stores and how the limit of 6 is counted. I assumed a booking is one student's place in a lesson, so two students sharing a lesson are two bookings, and count as two. |
| When Mai is desperate, may anyone go over 6? | If yes, I add an override with a recorded reason. I assumed no. |
| Is a Monday lesson ever allowed? One ran on 9 March. | If yes, closing days become a calendar Bright Path can edit, not a fixed rule. I assumed no. |
| What exactly are "mid-morning" and "mid-evening"? | Sets the earliest start and latest finish the tool accepts. I assumed 09:00 to 21:30, taken from the export. |
| Who runs the schedule while Mai is on leave? | If several people do, the tool needs logins and a record of who changed what. I assumed one person at the desk at a time. |
| If the tutor or the centre cancels late, does the family still pay? | Decides whether charging depends on who cancelled. I record who cancelled either way. |
| Is there a reason it has to be WhatsApp? Could tutors install a mobile app and get notifications there? | Shapes tutor notices, the next feature, not this one. If an app is fine, each tutor sees one current schedule and is notified of changes. If not, the tool has to send its updates through WhatsApp. |

### What does not hold together

| In the brief or the data | The reading I chose |
|---|---|
| A room holds one lesson at a time and lessons are one-to-one, but Mai pairs students on purpose. | Any lesson can hold two students. The second has to be added to that lesson on purpose, so an accidental double booking is still refused. |
| Bright Path wants the limit of 6 enforced, but Mai breaks it when desperate. | The stated rule wins over the habit. A seventh booking is refused. |
| Tomorrow is "final" at 16:00 today, but Mai messages tutors after 07:00 on the day itself. | 16:00 is the moment the schedule counts as told to the tutor. Later changes are allowed, but stay visible as changes. |
| Families may cancel free until 4 hours before, long after that cut-off. L005 was cancelled 5 h 45 min before, on the day itself, which is still free. | Both rules stand. Closing the gap takes faster notices, not a stricter booking rule. |
| The late-cancellation rule covers families only, but L017 was cancelled 80 minutes before because the tutor was sick. | Record who cancelled. Do not guess the charge. |
| The export is "what the centre actually ran", but L007 and L008 have one student in two rooms at once. | `booked` means it was on the sheet, not that the student attended. |
| Lessons start "mid-morning", but 10 of the 34 rows start at 09:00. | Opening hours are 09:00 to 21:30, the earliest start and latest finish in the export. |

### Where the export breaks the rules

| Rows | Finding |
|---|---|
| L007, L008 | Le Minh Chau is with two tutors at 09:00 on 4 March. This is the case Bright Path said can never happen again. |
| L033, L034 | Tutor T1 is in two rooms at 09:00 on 10 March. |
| L018, L021, L022, L024–L027 | Tutor T1 has 7 bookings on 6 March. The limit is 6. |
| L032 | A lesson on Monday 9 March, when the centre is closed. Its note says it was moved from Sunday, but the original slot is not recorded. |

L009 and L010 share a tutor, room and time, but are a legitimate exam pair. All 34 rows are loaded as they are, and the rule-breaking ones are marked as imported exceptions.

### Assumptions I had to invent

- In the export, the same name means the same student, because it has no student or family ID. In the tool, every student has their own id and a unique name.
- The rooms are R1 to R6. The export uses only R1 to R3, and lists 3 of the 12 tutors.
- Cancelled bookings do not count towards the limit of 6. No-shows do.
- Lessons can run back to back, with no gap.
- The tool is used only at the front desk, so there is no login.
- Rows dated after "today" (L028 to L034) are treated as upcoming bookings, although the export was taken on 10 March and says they ran.

## 2. Choosing what to build

1. **Clash-proof booking:** book, move and cancel, with double bookings refused. **(chosen)**
2. **Owner's overview:** today at a glance for Bright Path: who is free, and what needs attention.
3. **Tutor notices:** one current schedule per tutor, with late changes marked.
4. **Opened-slot alerts:** tell the tutor's next family when a slot is freed.
5. **Charges and pay:** late cancellations, no-shows and half-price pairs.
6. **Tutor availability:** who can teach what, and when, so a sick tutor can be covered.

### Why this one

- **Bright Path made it the test of the whole tool:** "if the system allows it, the system is broken."
- **It is still happening.** Eight days of data hold one double-booked student and one double-booked tutor.
- **The others depend on it.** A today view or a tutor notice built on a wrong schedule only spreads the mistake faster.
- **Mai leaves in eight weeks.** The rules she keeps in her head have to be in the system before then.
- **It fits in 2.5 hours.** It needs no messaging service, logins or phone app, and it can be proved: try to double book, and see it refused.

The strongest rival is tutor notices. Mai calls cancellations "the worst part", and they probably hurt more often than clashes do. I still put it second, because a notice is only as good as the schedule behind it.

**One overlap with the list.** Booking needs something to click on, so the chosen feature comes with a day grid. It opens on today and fits a laptop without scrolling, which covers much of Bright Path's "open the laptop and see today". I did not build the overview as a feature of its own.

### What this leaves broken

- Tutors still get their day over WhatsApp, and can still drive in for a cancelled lesson. This is the biggest cost of the choice.
- Families and tutors still cannot cancel for themselves. They have to reach Mai, so a message sent at night still waits until she enters it in the morning.
- A no-show cannot be recorded. The tool refuses any change to a lesson that has started, and a no-show is only known after the start. The export's one no-show (L015) is loaded and keeps its slot. A cancellation phoned in after the start cannot be entered either.
- Mai can no longer go over 6 bookings for a tutor in a day, even when she is desperate. Bright Path will surely need an exception at some point, and the tool has no way to allow one yet.
- The booking screen opens on today and shows every room without scrolling, but it is Mai's working screen. A view made for Bright Path, such as who is free or what needs attention, is not built.
- Mai still has to offer freed slots to families from memory, and work out charges by hand.

## 3. Design

### Data model

Five tables. A **lesson** is a tutor in a room at a time. A **booking** is one student's seat in that lesson.

```mermaid
erDiagram
    tutor   ||--o{ lesson  : teaches
    room    ||--o{ lesson  : hosts
    lesson  ||--|{ booking : "has 1 or 2 seats"
    student ||--o{ booking : takes
    booking |o--o| booking : "moved from"

    tutor {
        text id PK "T1"
        text name
        text subject
        text phone
    }
    room {
        text id PK "R1 to R6"
    }
    student {
        int id PK
        text name "unique"
    }
    lesson {
        int id PK
        text tutor_id FK
        text room_id FK
        tsrange during "start and end"
        bool active "false once nobody is left in it"
        text imported_exception "the rule it breaks, if any"
    }
    booking {
        int id PK
        int lesson_id FK
        int student_id FK
        int seat "1 or 2"
        text status "booked, no_show, cancelled, moved"
        bool active "true for booked and no_show"
        timestamp booked_at "empty for imported rows"
        timestamp closed_at "when it was cancelled or moved"
        text closed_by "family, tutor or centre"
        text close_reason
        int moved_from FK "the booking it replaces"
        tsrange during "copied from lesson"
        text export_ref "L001 to L034"
        text imported_exception
    }
```

**How real cases look in the tables**

| Case | `lesson` | `booking` |
|---|---|---|
| A normal lesson | 1 row | 1 row, seat 1 |
| Two students together (L009 and L010) | 1 row | 2 rows, seats 1 and 2 |
| A cancelled lesson | The row stays, `active` becomes false | The row stays as `cancelled`, with when, who and why |
| A moved lesson | The old row becomes inactive, and a new row is added | The old row becomes `moved`, and a new row points to it with `moved_from` |
| A no-show (L015) | Stays active, so the room and tutor stay taken | `no_show` |

**Why it is shaped this way**

- **Lesson and booking are separate** so that a room can hold one lesson at a time and still take two students. In a single table, the second student would look like a double booking.
- **A student has an id, not just a name**, so a spelling can be corrected without touching their bookings. Names are still unique, so the same name cannot be added twice by accident and slip past the clash check. The match is exact, so a different spelling or capital letter still gets through. If two students share a name, Mai makes the second one different, for example with an initial.
- **`during` is one time range, not a start and a length**, because Postgres can then refuse two overlapping ranges for the same tutor, room or student.
- **`booking` copies the lesson's time** so that the database itself can refuse a student in two places at once, the rule Bright Path cares most about. A constraint can only see its own table, so the alternative was to check this in code alone. A foreign key on both columns (`lesson_id`, `during`) makes it impossible for the copy to differ.
- **A lesson is not marked as a pair.** It is one if two students are in it. Mai can add the second student later, without having planned for it when she booked the first.
- **A cancellation frees the student's seat.** The room and tutor are freed when nobody is left in the lesson.

The full definition is in `schema.sql`.

### A booking cancelled or moved after the tutor was told

- Nothing is overwritten or deleted. A cancelled booking stays, with who cancelled, when and why.
- A move closes the old booking as `moved` and opens a new one that points back to it. If the new slot is refused, the old booking stands.
- A booking made or closed after 16:00 the day before is returned with `changed_after_cutoff: true`. This is worked out from the recorded times, not stored.

### Where each rule is enforced

| Rule | Where | Why |
|---|---|---|
| No overlap for a student, tutor or room | Database, and code first | The database makes it hold even if the code has a bug. The code checks first so the refusal can name the lesson in the way. |
| At most two students in a lesson | Database, and code first | Two numbered seats, each taken once. The code checks first to give a clear refusal. |
| Closed on Monday, 09:00 to 21:30, 60 or 90 minutes | Database | Each is a check on a single row. |
| At most 6 bookings per tutor per day | Code | It counts across rows, which a constraint cannot do. |
| No changing a lesson that has started | Code | It depends on "now". |
| A second student joins only when added to that lesson | Code | Booking the same tutor, room and time is refused. Otherwise an accidental double booking would pass as a shared lesson. |
| Nobody joins an imported exception | Code | That lesson already breaks a rule, and the new student would break it too. |
| No two students with the same name | Database | A unique rule on the name. |
| A no-show keeps its slot, a cancellation frees it | Database for the student, code for the room and tutor | A booking's `active` is worked out from its status by the database. The lesson's `active` is set by the code when the last student leaves. |
| A change after the 16:00 cut-off is marked | Code | It compares the recorded times whenever a booking is read. It marks a change, it never refuses one. |
| A late cancellation is charged in full | Not enforced | Charges are outside this feature. Who cancelled and when is recorded, so the charge can be worked out later. |

Changes run one at a time, under a lock on the `lesson` table. Without it, two requests could both take a tutor's sixth place. One front desk will not notice the wait.

**Imported exceptions.** The booking rules refuse four rows of the export (L008, L027, L032, L034), so they are loaded anyway with the reason. `seed.py` lists the four instead of working them out, so that it can send everything to a distant database at once. A test puts every row through the real rules and fails if the list is wrong. Only the row that could not be added is marked, not the one it clashed with, so the other stays protected. The overlap constraints skip those four, and only the code stops a new booking from clashing with them.

### API

| Endpoint | Purpose |
|---|---|
| `POST /bookings` | Book a student into a new lesson |
| `POST /lessons/{id}/students` | Add a second student to a lesson |
| `POST /bookings/{id}/move` | Change the time, length, tutor or room, or join another lesson, with who and why. Returns the new booking |
| `POST /bookings/{id}/cancel` | Cancel, with who and why |
| `GET /bookings?date=` | One day, including what was cancelled or moved away |
| `GET /choices` | The tutors, rooms and students the booking form offers, and which day is today |

A clash or a full tutor returns `409`, a time the centre does not teach `422`, and an unknown tutor, room, student, lesson or booking `404`.

**Rejected:** `PATCH /bookings/{id}`. A general edit would overwrite what the tutor was told, which is how the spreadsheet loses history.

**Stack:** Python with FastAPI, and Postgres, because Postgres can refuse overlapping time ranges itself. The screen is Next.js. `main.py` only checks the shape of a request. The rules and every query are in `scheduling.py`.

### The screen, and why Next.js rather than Expo

One page: today, one column per room, sized to fit a laptop without scrolling. Mai books by clicking an empty slot, and moves or cancels by clicking a lesson. A refusal is shown in words and the lesson in the way is highlighted. The page decides nothing: every change goes to the server, which is the only place that can refuse. The page repeats three rules, only to draw the screen and to avoid offering what the server would refuse: closed on Monday, the hours 09:00 to 21:30, and the limit of 6 behind each tutor's bar.

**The trade-off: we chose Next.js for now because of the time limit. In the long term this should be cross-platform**, with one Expo (React Native) codebase for web, iPhone and Android.

| | Next.js, chosen now | Expo, the long-term direction |
|---|---|---|
| Fits | Mai and Bright Path, on a laptop | Tutors and families, on their phones |
| Gains | Quickest to build and demo in 2.5 hours | Phone notifications, so a late cancellation reaches a tutor before they leave home |
| Costs | The screen has to be rebuilt for phones | More setup now, and notifications also need logins and a sending service |

- **What we would rewrite:** the screen, in `web/`. **What we would keep:** the API, the rules, the database and their tests, because a phone app would call the same endpoints.
- **How we would roll it out:** tutors first. There are 12, so Bright Path can require the app. Families can choose the app or stay on WhatsApp.

## 4. Reflection

### What I would build next, with another week

- **Tutor notices**, the feature I placed second: one current schedule per tutor, and a notice for every change after the cut-off. The late mark is already worked out for each booking, so this builds on what is here.
- **Recording a no-show**, and a way to go over the limit of 6 with a recorded reason, if Bright Path wants one.
- **Logins and a record of who changed what**, before Mai goes on leave and someone else takes the desk.

### What I know is weak

- **A no-show cannot be recorded**, because nothing can change after a lesson starts.
- **Two values are kept right by the code, not the database:** a lesson's `active`, and the `imported_exception` mark, which sits on both the lesson and the booking. Only the copied `during` is guarded by a foreign key.
- **Every change locks the whole `lesson` table.** That is right for one front desk and wrong for many users.
- **The screen has no tests**, and it repeats three rules that also live on the server. Changing the limit of 6 means changing it in two places.
- **Student names are matched exactly**, so the same student can still be entered twice with a different spelling.
- **There is no login.** That is acceptable at one desk, and not for anything reachable from the internet.
- **Counting a shared lesson as two bookings towards the limit of 6 is my guess.** It is the first thing I would ask Bright Path.
- **The four imported exceptions are listed by hand.** A test checks the list against the real rules, but the list and the rules are still two things.

### Where the AI assistant helped

- **Checking this document against the code before submitting.** It found claims that were no longer true, for example that the screen holds no rules, and that the cut-off rule sat in the HTTP layer while I had written that all rules were in `scheduling.py`. I fixed both.

### A suggestion I threw away

**A family phone number on each student**, so that two students with the same name could be told apart. An earlier version had it: a second student with a taken name needed a phone number.

I removed it. The export has no phone numbers, so every imported student had none, and the rule guarded a case that the data does not contain. It also added a form field and a rule that was harder to explain than "names are unique". When two students do share a name, Mai adds an initial. The right fix for that case is a family record, which belongs with charges, not with booking.
