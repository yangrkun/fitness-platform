-- ============================================================
-- P3 方案市场：training_plan 补 5 列
-- 用法（已有库执行一次，不要重复执行）：
--   docker exec -i fitness-mysql mysql --default-character-set=utf8mb4 \
--     -uroot -pfitness_root_pwd fitness_db < sql/migrations/2026-12-09_p3_plan_market.sql
-- 验证：
--   docker exec fitness-mysql mysql --default-character-set=utf8mb4 \
--     -uroot -pfitness_root_pwd -N -e "use fitness_db; show columns from training_plan;" \
--     | grep -E "is_public|price|title|summary|copied_from"
-- 说明：sql/init.sql 已同步这 5 列，新建库无需执行本脚本。
-- ============================================================

ALTER TABLE `training_plan`
  ADD COLUMN `is_public` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否公开到方案市场' AFTER `created_at`,
  ADD COLUMN `price` DECIMAL(8,2) NOT NULL DEFAULT 0.00 COMMENT '解锁价格，0=免费' AFTER `is_public`,
  ADD COLUMN `title` VARCHAR(60) NOT NULL DEFAULT '' COMMENT '方案市场标题' AFTER `price`,
  ADD COLUMN `summary` VARCHAR(200) NOT NULL DEFAULT '' COMMENT '一句话简介' AFTER `title`,
  ADD COLUMN `copied_from` BIGINT NULL DEFAULT NULL COMMENT '复制来源计划ID' AFTER `summary`;
