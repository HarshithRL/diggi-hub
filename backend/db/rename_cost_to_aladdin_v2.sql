-- One-shot: rename hub module slug cost → aladdin-v2 (preserves module id / grants).
-- Hub DB (HUB_DB_SCHEMA, default ds_hub):
UPDATE modules
SET slug = 'aladdin-v2', name = 'Aladdin V2'
WHERE slug = 'cost';

-- Agent DB (AGENT_DB_SCHEMA, default ds_agent) — run separately:
-- UPDATE conversations SET module_id = 'aladdin-v2' WHERE module_id = 'cost';
