-- Schema for Payments Transactional PostgreSQL DB
-- Tablas: transacciones, payment_links, mp_notifications

-- ── Function: touch_updated_at ───────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ── Table: transacciones ─────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS transacciones (
    id                  SERIAL  PRIMARY KEY,
    payment_id          VARCHAR(100) UNIQUE NOT NULL,
    amount              DECIMAL(10,2)    NOT NULL,
    currency            VARCHAR(10)  DEFAULT 'PEN',
    status              VARCHAR(20),
    status_detail       VARCHAR(100),
    status_code         VARCHAR(20),
    external_reference  VARCHAR(200),    -- p.ej. WA_<telefono>_<fecha> o matricula_<id>
    payer_id            VARCHAR(100),
    payer_email         VARCHAR(255),
    payer_name          VARCHAR(255),
    payer_phone         VARCHAR(50),
    payment_method      VARCHAR(50),
    transaction_amount  DECIMAL(10,2),
    mp_preference_id    VARCHAR(100),
    date_approved       TIMESTAMP,
    date_created        TIMESTAMP,
    date_last_updated   TIMESTAMP,
    fecha_registro      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_amount_nonneg       CHECK (amount             >= 0),
    CONSTRAINT chk_trans_amount_nonneg CHECK (transaction_amount IS NULL OR transaction_amount >= 0)
);

DROP TRIGGER IF EXISTS touch_transacciones_updated_at ON transacciones;
CREATE TRIGGER touch_transacciones_updated_at
    BEFORE UPDATE ON transacciones
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

-- ── Table: payment_links ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS payment_links (
    id                 SERIAL PRIMARY KEY,
    enrollment_id      INTEGER,                       -- referencia a centro_idiomas.enrollments(id)
    external_reference VARCHAR(200) UNIQUE NOT NULL,
    amount             DECIMAL(10,2) NOT NULL,
    currency           VARCHAR(10) DEFAULT 'PEN',
    status             VARCHAR(20) DEFAULT 'pending',
    link_url           TEXT,
    preference_id      VARCHAR(100),
    date_created       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_expires       TIMESTAMP,
    created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

DROP TRIGGER IF EXISTS touch_payment_links_updated_at ON payment_links;
CREATE TRIGGER touch_payment_links_updated_at
    BEFORE UPDATE ON payment_links
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

-- ── Table: mp_notifications ─────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS mp_notifications (
    id               SERIAL PRIMARY KEY,
    notification_id  VARCHAR(100) UNIQUE,
    payload          JSONB,
    received_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ── Indexes ─────────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_transacciones_payment_id   ON transacciones(payment_id);
CREATE INDEX IF NOT EXISTS idx_transacciones_external_ref ON transacciones(external_reference);
CREATE INDEX IF NOT EXISTS idx_payment_links_external_ref ON payment_links(external_reference);
CREATE INDEX IF NOT EXISTS idx_mp_notifications_received  ON mp_notifications(received_at);
