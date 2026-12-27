-- The schedule. Times are Da Nang local time without a zone: there is one
-- centre, and Vietnam has no daylight saving.

DROP TABLE IF EXISTS booking, lesson, student, room, tutor;

-- Lets one exclusion constraint mix "same tutor" (=) with "overlapping time" (&&).
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE tutor (
    id      text PRIMARY KEY,
    name    text NOT NULL,
    subject text NOT NULL,
    phone   text NOT NULL
);

CREATE TABLE room (id text PRIMARY KEY);

CREATE TABLE student (
    id           integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         text NOT NULL,
    family_phone text,  -- empty for imported students: the export does not say
    -- Two students may share a name, but only if a phone number tells them apart.
    -- Otherwise one person entered twice would slip past the clash check.
    CONSTRAINT same_name_needs_a_phone UNIQUE NULLS NOT DISTINCT (name, family_phone)
);

-- One tutor in one room for one stretch of time.
CREATE TABLE lesson (
    id       integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tutor_id text    NOT NULL CONSTRAINT known_tutor REFERENCES tutor,
    room_id  text    NOT NULL CONSTRAINT known_room REFERENCES room,
    during   tsrange NOT NULL,
    -- False once nobody is left in the lesson. Frees the tutor and the room.
    active   boolean NOT NULL DEFAULT true,
    -- Why this row breaks a rule. Only seed.py sets it, for lessons that really ran.
    imported_exception text,

    UNIQUE (id, during),  -- target of the foreign key in booking

    CONSTRAINT one_lesson_per_tutor EXCLUDE USING gist (tutor_id WITH =, during WITH &&)
        WHERE (active AND imported_exception IS NULL),
    CONSTRAINT one_lesson_per_room EXCLUDE USING gist (room_id WITH =, during WITH &&)
        WHERE (active AND imported_exception IS NULL),
    CONSTRAINT closed_on_monday
        CHECK (extract(isodow FROM lower(during)) <> 1 OR imported_exception IS NOT NULL),
    CONSTRAINT opening_hours CHECK (
        lower(during)::time >= '09:00' AND upper(during)::time <= '21:30'
        AND lower(during)::date = upper(during)::date),
    CONSTRAINT sixty_or_ninety_minutes
        CHECK (upper(during) - lower(during) IN (interval '60 min', interval '90 min'))
);

-- One student's place in a lesson. Rows are closed, never deleted or overwritten.
CREATE TABLE booking (
    id         integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    lesson_id  integer NOT NULL,
    student_id integer NOT NULL CONSTRAINT known_student REFERENCES student,
    seat       integer NOT NULL,
    status     text    NOT NULL CHECK (status IN ('booked', 'no_show', 'cancelled', 'moved')),
    -- A no-show still holds the slot. A cancelled or moved booking does not.
    active     boolean GENERATED ALWAYS AS (status IN ('booked', 'no_show')) STORED,

    booked_at    timestamp,  -- empty for imported rows: the export does not say
    closed_at    timestamp,
    closed_by    text CHECK (closed_by IN ('family', 'tutor', 'centre')),
    close_reason text,
    moved_from   integer UNIQUE REFERENCES booking,

    export_ref         text UNIQUE,  -- L001 to L034
    imported_exception text,

    -- Copied from lesson so the constraint below can see it.
    -- The foreign key makes a copy that differs from the lesson impossible.
    during tsrange NOT NULL,
    FOREIGN KEY (lesson_id, during) REFERENCES lesson (id, during),

    CONSTRAINT one_place_per_student EXCLUDE USING gist (student_id WITH =, during WITH &&)
        WHERE (status IN ('booked', 'no_show') AND imported_exception IS NULL),
    CONSTRAINT seat_exists CHECK (seat IN (1, 2)),
    CONSTRAINT closed_rows_say_when_and_who CHECK (
        (status IN ('cancelled', 'moved')) = (closed_at IS NOT NULL)
        AND (closed_at IS NULL) = (closed_by IS NULL))
);

-- With seat_exists, this caps a lesson at two students.
CREATE UNIQUE INDEX one_student_per_seat ON booking (lesson_id, seat)
    WHERE status IN ('booked', 'no_show');

-- Supabase also serves this schema over a public web API. With row level security
-- on and no policies, that API sees nothing. The app owns the tables, so it is
-- not affected.
ALTER TABLE tutor   ENABLE ROW LEVEL SECURITY;
ALTER TABLE room    ENABLE ROW LEVEL SECURITY;
ALTER TABLE student ENABLE ROW LEVEL SECURITY;
ALTER TABLE lesson  ENABLE ROW LEVEL SECURITY;
ALTER TABLE booking ENABLE ROW LEVEL SECURITY;
