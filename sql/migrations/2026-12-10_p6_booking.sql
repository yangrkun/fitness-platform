-- ============================================================
-- P6 场馆预约：新增 booking 表
-- 新表也可由后端启动时的 create_all 自动建；本脚本用于手工同步已有库。
-- 用法（已有库执行一次；CREATE TABLE IF NOT EXISTS 可重复执行）：
--   docker exec -i fitness-mysql mysql --default-character-set=utf8mb4 \
--     -uroot -pfitness_root_pwd fitness_db < sql/migrations/2026-12-10_p6_booking.sql
-- ============================================================

CREATE TABLE IF NOT EXISTS `booking` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '预约ID',
  `user_id` BIGINT NOT NULL COMMENT '预约人ID',
  `place_id` VARCHAR(64) NOT NULL COMMENT '高德 POI ID',
  `place_name` VARCHAR(100) NOT NULL COMMENT '场馆名称',
  `place_address` VARCHAR(255) NOT NULL DEFAULT '' COMMENT '场馆地址',
  `place_lng` FLOAT NULL COMMENT '经度',
  `place_lat` FLOAT NULL COMMENT '纬度',
  `booking_time` DATETIME NOT NULL COMMENT '预约时间',
  `status` VARCHAR(16) NOT NULL DEFAULT 'pending' COMMENT 'pending/finished/cancelled',
  `remark` VARCHAR(100) NULL COMMENT '备注',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_booking_user_id_id` (`user_id`, `id`),
  CONSTRAINT `fk_booking_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='场馆预约';
