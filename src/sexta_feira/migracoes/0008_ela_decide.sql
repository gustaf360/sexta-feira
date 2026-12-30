-- Ela decide provedor/modelo sozinha (correção de Gustavo):
-- o padrão gravado "manual" era semente da 0002, não escolha dele.
-- Vira automático, salvo override avançado explícito já marcado.
INSERT OR IGNORE INTO settings (key, value) VALUES ('router_override_explicit', '0');
UPDATE settings
   SET value = 'auto'
 WHERE key = 'router_mode'
   AND value = 'manual'
   AND COALESCE((SELECT value FROM settings WHERE key = 'router_override_explicit'), '0') <> '1';
INSERT OR IGNORE INTO settings (key, value) VALUES ('router_mode', 'auto');
