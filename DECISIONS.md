# Decisions

**In short:** I am building clash-proof booking: book, move and cancel a lesson, with double bookings refused. Tutors hearing about changes too late is the next problem, and this does not fix it.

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
| A room holds one lesson at a time and lessons are one-to-one, but Mai pairs students on purpose. | Any lesson can hold two students. The second has to be added to that lesson by name, so an accidental double booking is still refused. |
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

- In the export, the same name means the same student, because it has no student or family ID. In the tool, every student has their own id.
- The rooms are R1 to R6. The export uses only R1 to R3, and lists 3 of the 12 tutors.
- Cancelled bookings do not count towards the limit of 6. No-shows do.
- Lessons can run back to back, with no gap.
- The tool is used only at the front desk, so there is no login.

## 2. Choosing what to build

1. **Clash-proof booking:** book, move and cancel, with double bookings refused. **(chosen)**
2. **Today view:** the whole day on one screen.
3. **Tutor notices:** one current schedule per tutor, with late changes marked.
4. **Opened-slot alerts:** tell the tutor's next family when a slot is freed.
5. **Charges and pay:** late cancellations, no-shows and half-price pairs.
6. **Tutor availability:** who can teach what, and when, so a sick tutor can be covered.

### Why this one

- **Bright Path made it the test of the whole tool:** "if the system allows it, the system is broken."
- **It is still happening.** Eight days of data hold one double-booked student and one double-booked tutor.
- **The others depend on it.** A today view or a tutor notice built on a wrong schedule only spreads the mistake faster.
- **Mai leaves in eight weeks.** The rules she keeps in her head have to be in the system before then.
- **It fits in 2.5 hours.** It needs no messaging service or polished screen, and it can be proved: try to double book, and see it refused.

The strongest rival is tutor notices. Mai calls cancellations "the worst part", and they probably hurt more often than clashes do. I still put it second, because a notice is only as good as the schedule behind it.

### What this leaves broken

- Tutors still get their day over WhatsApp, and can still drive in for a cancelled lesson. This is the biggest cost of the choice.
- Families and tutors still cannot cancel for themselves. They have to reach Mai, so a message sent at night still waits until she enters it in the morning.
- Mai can no longer go over 6 bookings for a tutor in a day, even when she is desperate. Bright Path will surely need an exception at some point, and the tool has no way to allow one yet.
- The booking screen opens on today and shows every room without scrolling, but it is Mai's working screen. A view made for Bright Path, such as who is free or what needs attention, is not built.
- Mai still has to offer freed slots to families from memory, and work out charges by hand.
