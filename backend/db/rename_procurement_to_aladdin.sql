-- One-shot: rename hub module slug procurement → aladdin (preserves module id / grants).
UPDATE modules
SET slug = 'aladdin', name = 'Aladdin'
WHERE slug = 'procurement';
