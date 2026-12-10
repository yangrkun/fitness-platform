-- 2026-12-10 P7 补丁：评论支持回复（一层楼中楼）
-- 直接对已有库执行即可，不需要重建容器。
ALTER TABLE `post_comment`
  ADD COLUMN `parent_id` BIGINT NOT NULL DEFAULT 0 COMMENT '所属根评论ID，0 表示直接评论动态',
  ADD COLUMN `reply_to_user_id` BIGINT NOT NULL DEFAULT 0 COMMENT '被回复用户ID',
  ADD COLUMN `reply_to_nickname` VARCHAR(50) NOT NULL DEFAULT '' COMMENT '被回复人昵称快照',
  ADD KEY `idx_post_comment_parent` (`parent_id`);