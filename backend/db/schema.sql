-- DiggiHub: PostgreSQL / Lakebase initial schema (proposed).
-- Run through a migration tool. The application maintains updated_at on writes.
BEGIN;

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    identity_issuer TEXT NOT NULL,
    identity_subject TEXT NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'user' CHECK (role IN ('admin', 'user')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    -- Uploaded avatar bytes (not credentials). Limits are config-driven in profile.yml.
    profile_pic BYTEA NULL,
    profile_pic_type VARCHAR(100) NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (identity_issuer, identity_subject)
);
CREATE INDEX users_email_idx ON users (lower(email));

CREATE TABLE modules (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,
    description TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE models (
    id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    model_type VARCHAR(30) NOT NULL CHECK (model_type IN ('llm', 'embedding')),
    publisher VARCHAR(100) NOT NULL,
    endpoint_name VARCHAR(255),
    release_date DATE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE connectors (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Module-level model allowlist.
CREATE TABLE module_models (
    module_id VARCHAR(50) NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    model_id VARCHAR(100) NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    granted_by UUID REFERENCES users(id) ON DELETE SET NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (module_id, model_id)
);
CREATE INDEX module_models_model_idx ON module_models (model_id);

-- User-level module allowlist.
CREATE TABLE user_modules (
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    module_id VARCHAR(50) NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    granted_by UUID REFERENCES users(id) ON DELETE SET NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, module_id)
);
CREATE INDEX user_modules_module_idx ON user_modules (module_id);

-- User-specific model allowlist, constrained to existing parent grants.
CREATE TABLE user_module_models (
    user_id UUID NOT NULL,
    module_id VARCHAR(50) NOT NULL,
    model_id VARCHAR(100) NOT NULL,
    granted_by UUID REFERENCES users(id) ON DELETE SET NULL,
    granted_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, module_id, model_id),
    FOREIGN KEY (user_id, module_id)
        REFERENCES user_modules(user_id, module_id) ON DELETE CASCADE,
    FOREIGN KEY (module_id, model_id)
        REFERENCES module_models(module_id, model_id) ON DELETE CASCADE
);
CREATE INDEX user_module_models_module_model_idx ON user_module_models (module_id, model_id);

-- Effective authorization. Endpoint readiness is checked separately by runtime.
CREATE VIEW effective_user_models AS
SELECT umm.user_id, umm.module_id, umm.model_id,
       m.name AS model_name, m.model_type, m.endpoint_name
FROM user_module_models AS umm
JOIN user_modules AS um ON (um.user_id, um.module_id) = (umm.user_id, umm.module_id)
JOIN module_models AS mm ON (mm.module_id, mm.model_id) = (umm.module_id, umm.model_id)
JOIN users AS u ON u.id = umm.user_id
JOIN modules AS mod ON mod.id = umm.module_id
JOIN models AS m ON m.id = umm.model_id
WHERE u.is_active AND mod.is_active AND m.is_active;

-- Example connector seed (no credentials or grants).
INSERT INTO connectors (id, name, type) VALUES
    ('C01', 'Databricks', 'default'),
    ('C02', 'MS Office', 'external'),
    ('C03', 'External Models', 'external');

COMMIT;
