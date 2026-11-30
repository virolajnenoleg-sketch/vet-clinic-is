-- Схема базы данных информационной системы автосервиса (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    login         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('ADMIN','MECHANIC')),
    full_name     TEXT NOT NULL,
    is_active     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS mechanics (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id        INTEGER NOT NULL UNIQUE REFERENCES users(id),
    full_name      TEXT NOT NULL,
    specialization TEXT NOT NULL,
    phone          TEXT
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    client_type TEXT NOT NULL DEFAULT 'PERSON' CHECK (client_type IN ('PERSON','COMPANY')),
    phone       TEXT NOT NULL,
    email       TEXT,
    address     TEXT
);

CREATE TABLE IF NOT EXISTS cars (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id     INTEGER NOT NULL REFERENCES clients(id),
    brand         TEXT NOT NULL,
    model         TEXT NOT NULL,
    year          INTEGER NOT NULL CHECK (year BETWEEN 1980 AND 2100),
    license_plate TEXT NOT NULL UNIQUE,
    vin           TEXT NOT NULL UNIQUE CHECK (length(vin) = 17),
    mileage       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS price_list (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    price      REAL NOT NULL CHECK (price >= 0),
    norm_hours REAL NOT NULL CHECK (norm_hours > 0)
);

CREATE TABLE IF NOT EXISTS spare_parts (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    article TEXT NOT NULL UNIQUE,
    name    TEXT NOT NULL,
    brand   TEXT,
    price   REAL NOT NULL CHECK (price >= 0),
    stock   INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    number                TEXT UNIQUE,
    created_at            TEXT NOT NULL,
    client_id             INTEGER NOT NULL REFERENCES clients(id),
    car_id                INTEGER NOT NULL REFERENCES cars(id),
    admin_id              INTEGER NOT NULL REFERENCES users(id),
    order_type            TEXT NOT NULL CHECK (order_type IN ('SERVICE','DIAGNOSTICS','BODY')),
    status                TEXT NOT NULL DEFAULT 'REGISTERED'
                          CHECK (status IN ('REGISTERED','AGREED','IN_REPAIR','READY','COMPLETED','CANCELED')),
    complaint             TEXT,
    preliminary_diagnosis TEXT,
    mileage_in            INTEGER,
    discount_percent      REAL NOT NULL DEFAULT 0 CHECK (discount_percent BETWEEN 0 AND 100),
    total_cost            REAL NOT NULL DEFAULT 0,
    planned_end           TEXT,
    ready_at              TEXT,
    handed_at             TEXT,
    admin_comment         TEXT
);

CREATE TABLE IF NOT EXISTS order_items (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    item_type  TEXT NOT NULL CHECK (item_type IN ('WORK','PART')),
    ref_id     INTEGER NOT NULL,
    name       TEXT NOT NULL,
    quantity   REAL NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    total      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS stages (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id      INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    position      INTEGER NOT NULL,
    name          TEXT NOT NULL,
    mechanic_id   INTEGER REFERENCES mechanics(id),
    norm_hours    REAL NOT NULL DEFAULT 1,
    priority      INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 3),
    status        TEXT NOT NULL DEFAULT 'NOT_STARTED'
                  CHECK (status IN ('NOT_STARTED','IN_PROGRESS','DONE','REWORK')),
    planned_start TEXT NOT NULL,
    planned_end   TEXT NOT NULL,
    actual_start  TEXT,
    actual_end    TEXT,
    rework_reason TEXT,
    CHECK (planned_end >= planned_start),
    CHECK (actual_end IS NULL OR actual_start IS NULL OR actual_end >= actual_start)
);

CREATE TABLE IF NOT EXISTS stage_comments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    stage_id          INTEGER NOT NULL REFERENCES stages(id) ON DELETE CASCADE,
    author_id         INTEGER NOT NULL REFERENCES users(id),
    created_at        TEXT NOT NULL,
    text              TEXT NOT NULL,
    visible_to_client INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS documents (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id          INTEGER REFERENCES orders(id) ON DELETE CASCADE,
    car_id            INTEGER REFERENCES cars(id),
    stage_id          INTEGER REFERENCES stages(id) ON DELETE SET NULL,
    title             TEXT NOT NULL,
    doc_type          TEXT NOT NULL,
    file_name         TEXT NOT NULL,
    stored_name       TEXT NOT NULL,
    uploaded_at       TEXT NOT NULL,
    uploaded_by       INTEGER NOT NULL REFERENCES users(id),
    visible_to_client INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS order_history (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id          INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    changed_at        TEXT NOT NULL,
    user_id           INTEGER REFERENCES users(id),
    change_type       TEXT NOT NULL,
    old_value         TEXT,
    new_value         TEXT,
    visible_to_client INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS access_links (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL,
    revoked    INTEGER NOT NULL DEFAULT 0,
    revoked_at TEXT
);

CREATE TABLE IF NOT EXISTS bookings (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    client_name  TEXT NOT NULL,
    phone        TEXT NOT NULL,
    car_info     TEXT NOT NULL,
    service_type TEXT NOT NULL,
    comment      TEXT,
    created_at   TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','CANCELED')),
    cancel_token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS time_slots (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_start   TEXT NOT NULL,
    duration_min INTEGER NOT NULL DEFAULT 60,
    post_no      INTEGER NOT NULL,
    status       TEXT NOT NULL DEFAULT 'FREE' CHECK (status IN ('FREE','BOOKED','CANCELED')),
    booking_id   INTEGER REFERENCES bookings(id),
    UNIQUE (slot_start, post_no)
);

CREATE INDEX IF NOT EXISTS idx_orders_status   ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_created  ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_cars_vin        ON cars(vin);
CREATE INDEX IF NOT EXISTS idx_stages_order    ON stages(order_id, position);
CREATE INDEX IF NOT EXISTS idx_stages_mechanic ON stages(mechanic_id, status);
CREATE INDEX IF NOT EXISTS idx_slots_start     ON time_slots(slot_start, status);
