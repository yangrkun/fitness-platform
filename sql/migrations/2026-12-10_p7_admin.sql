-- ============================================================
-- P7 极简后台：user 增加管理员/禁用标记，新增 admin_log 写操作日志
-- 已有库执行一次（ALTER TABLE 不可重复执行）：
--   docker exec -i fitness-mysql mysql --default-character-set=utf8mb4 \
--     -uroot -pfitness_root_pwd fitness_db < sql/migrations/2026-12-10_p7_admin.sql
-- 执行后把 demo 设为管理员（seed_demo.sql 里也会做一次，保持幂等）：
--   UPDATE `user` SET `is_admin` = 1 WHERE `username` = 'demo';
-- ============================================================

ALTER TABLE `user` ADD COLUMN `is_admin` TINYINT(1) NOT NULL DEFAULT 0;
ALTER TABLE `user` ADD COLUMN `disabled` TINYINT(1) NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS `admin_log` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `admin_id` INT NOT NULL,
  `action` VARCHAR(40) NOT NULL,
  `target_type` VARCHAR(30) NOT NULL,
  `target_id` INT NOT NULL,
  `detail` VARCHAR(255) DEFAULT '',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX `idx_admin_log_create_time` (`create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='后台写操作日志';
