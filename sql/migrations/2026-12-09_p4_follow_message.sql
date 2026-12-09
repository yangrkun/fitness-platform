-- ============================================================
-- P4 关注 + 私信：新增 user_follow / direct_message 两张表
-- 新表也可由后端启动时的 create_all 自动建；本脚本用于手工同步已有库。
-- 用法（已有库执行一次；CREATE TABLE IF NOT EXISTS 可重复执行）：
--   docker exec -i fitness-mysql mysql --default-character-set=utf8mb4 \
--     -uroot -pfitness_root_pwd fitness_db < sql/migrations/2026-12-09_p4_follow_message.sql
-- ============================================================

CREATE TABLE IF NOT EXISTS `user_follow` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '关注ID',
  `follower_id` BIGINT NOT NULL COMMENT '关注发起人ID',
  `followee_id` BIGINT NOT NULL COMMENT '被关注人ID',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '关注时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_follow_pair` (`follower_id`, `followee_id`),
  KEY `idx_user_follow_followee` (`followee_id`),
  CONSTRAINT `fk_user_follow_follower`
    FOREIGN KEY (`follower_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_user_follow_followee`
    FOREIGN KEY (`followee_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户关注关系';

CREATE TABLE IF NOT EXISTS `direct_message` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '私信ID',
  `from_user_id` BIGINT NOT NULL COMMENT '发送人ID',
  `to_user_id` BIGINT NOT NULL COMMENT '接收人ID',
  `content` VARCHAR(500) NOT NULL COMMENT '私信内容',
  `is_read` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否已读',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发送时间',
  PRIMARY KEY (`id`),
  KEY `idx_direct_message_to_id` (`to_user_id`, `id`),
  KEY `idx_direct_message_from` (`from_user_id`),
  CONSTRAINT `fk_direct_message_from`
    FOREIGN KEY (`from_user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_direct_message_to`
    FOREIGN KEY (`to_user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户私信';
