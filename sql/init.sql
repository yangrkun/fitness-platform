-- ============================================================
-- 燃动 FitCoach 数据库初始化脚本（MySQL 8.0）
-- 执行方式：mysql -u root -p < sql/init.sql
-- ============================================================

CREATE DATABASE IF NOT EXISTS fitness_db
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE fitness_db;

-- 1. 用户表
CREATE TABLE IF NOT EXISTS `user` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username` VARCHAR(50) NOT NULL COMMENT '用户名（登录名，也是展示的 ID）',
  `password` VARCHAR(255) NOT NULL COMMENT 'bcrypt 密码哈希',
  `phone` VARCHAR(20) DEFAULT NULL COMMENT '手机号，验证码登录按它匹配',
  `is_admin` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否管理员',
  `disabled` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否禁用',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_username` (`username`),
  UNIQUE KEY `uk_user_phone` (`phone`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- 2. 健身项目表
CREATE TABLE IF NOT EXISTS `fitness_project` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '项目ID',
  `user_id` BIGINT NOT NULL COMMENT '所属用户ID',
  `project_name` VARCHAR(100) NOT NULL COMMENT '项目名称',
  `goal` VARCHAR(100) NOT NULL COMMENT '健身目标',
  `height` FLOAT NOT NULL COMMENT '身高 cm',
  `weight` FLOAT NOT NULL COMMENT '体重 kg',
  `age` INT NOT NULL COMMENT '年龄',
  `gender` VARCHAR(10) NOT NULL COMMENT '性别',
  `fit_level` VARCHAR(50) NOT NULL COMMENT '健身基础',
  `injury` TEXT NOT NULL COMMENT '伤病情况',
  `equipment` TEXT NOT NULL COMMENT '可用器械',
  `week_train_days` INT NOT NULL COMMENT '每周可训练天数',
  `diet_taboo` TEXT NOT NULL COMMENT '饮食忌口&过敏',
  `system_prompt` TEXT NOT NULL COMMENT '后端自动拼接的教练提示词',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_fitness_project_user` (`user_id`),
  CONSTRAINT `fk_fitness_project_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='健身项目表';

-- 3. 对话记录表
CREATE TABLE IF NOT EXISTS `chat_history` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '消息ID',
  `project_id` BIGINT NOT NULL COMMENT '所属健身项目ID',
  `role` VARCHAR(20) NOT NULL COMMENT '角色：user / assistant',
  `content` TEXT NOT NULL COMMENT '消息内容',
  `references_json` TEXT NULL COMMENT 'RAG 证据 JSON',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_chat_history_project` (`project_id`),
  CONSTRAINT `fk_chat_history_project`
    FOREIGN KEY (`project_id`) REFERENCES `fitness_project` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='对话记录表';

-- 4. 周训练计划表
CREATE TABLE IF NOT EXISTS `training_plan` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划ID',
  `project_id` BIGINT NOT NULL COMMENT '所属健身项目ID',
  `week_start` DATE NOT NULL COMMENT '周一日期',
  `week_label` VARCHAR(40) NOT NULL COMMENT '周显示标签',
  `goal_snapshot` VARCHAR(255) NOT NULL COMMENT '生成时目标快照',
  `raw_json` TEXT NOT NULL COMMENT '模型原始 JSON 输出',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `is_public` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否公开到方案市场',
  `price` DECIMAL(8,2) NOT NULL DEFAULT 0.00 COMMENT '解锁价格，0=免费',
  `title` VARCHAR(60) NOT NULL DEFAULT '' COMMENT '方案市场标题',
  `summary` VARCHAR(200) NOT NULL DEFAULT '' COMMENT '一句话简介',
  `copied_from` BIGINT NULL DEFAULT NULL COMMENT '复制来源计划ID',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_training_plan_project_week` (`project_id`, `week_start`),
  KEY `idx_training_plan_project` (`project_id`),
  CONSTRAINT `fk_training_plan_project`
    FOREIGN KEY (`project_id`) REFERENCES `fitness_project` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='周训练计划表';

-- 5. 计划每日表
CREATE TABLE IF NOT EXISTS `training_plan_day` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划日ID',
  `plan_id` BIGINT NOT NULL COMMENT '所属计划ID',
  `day_index` TINYINT NOT NULL COMMENT '0-6，0=周一',
  `day_label` VARCHAR(10) NOT NULL COMMENT '周一至周日',
  `focus` VARCHAR(60) NOT NULL COMMENT '训练部位/休息',
  `is_rest` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否休息日',
  `sort_order` INT NOT NULL COMMENT '排序',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_training_plan_day_plan_day` (`plan_id`, `day_index`),
  KEY `idx_training_plan_day_plan` (`plan_id`),
  CONSTRAINT `fk_training_plan_day_plan`
    FOREIGN KEY (`plan_id`) REFERENCES `training_plan` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划每日表';

-- 6. 计划动作表
CREATE TABLE IF NOT EXISTS `training_plan_item` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '计划动作ID',
  `day_id` BIGINT NOT NULL COMMENT '所属计划日ID',
  `exercise` VARCHAR(60) NOT NULL COMMENT '动作名称',
  `sets` INT NOT NULL COMMENT '组数',
  `reps` VARCHAR(20) NOT NULL COMMENT '次数/时长',
  `rest_seconds` INT NOT NULL COMMENT '组间休息秒数',
  `note` VARCHAR(255) NOT NULL COMMENT '动作提示',
  `sort_order` INT NOT NULL COMMENT '当日排序',
  PRIMARY KEY (`id`),
  KEY `idx_training_plan_item_day` (`day_id`),
  CONSTRAINT `fk_training_plan_item_day`
    FOREIGN KEY (`day_id`) REFERENCES `training_plan_day` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划动作表';

-- 7. 计划动作打卡表
CREATE TABLE IF NOT EXISTS `plan_checkin` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '打卡ID',
  `item_id` BIGINT NOT NULL COMMENT '计划动作ID',
  `completed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '完成时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_plan_checkin_item` (`item_id`),
  CONSTRAINT `fk_plan_checkin_item`
    FOREIGN KEY (`item_id`) REFERENCES `training_plan_item` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='计划动作打卡表';

-- 8. 大模型调用统计表（成本与耗时）
CREATE TABLE IF NOT EXISTS `llm_call_log` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '记录ID',
  `scene` VARCHAR(20) NOT NULL COMMENT '调用场景：chat/welcome/plan/rerank',
  `model` VARCHAR(60) NOT NULL DEFAULT '' COMMENT '模型名',
  `prompt_tokens` INT NOT NULL DEFAULT 0 COMMENT '输入 token',
  `completion_tokens` INT NOT NULL DEFAULT 0 COMMENT '输出 token',
  `total_tokens` INT NOT NULL DEFAULT 0 COMMENT '合计 token',
  `duration_ms` INT NOT NULL DEFAULT 0 COMMENT '耗时毫秒',
  `success` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否成功',
  `estimated` TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'token 是否为本地估算',
  `project_id` BIGINT NULL COMMENT '关联项目（可空）',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '调用时间',
  PRIMARY KEY (`id`),
  KEY `idx_llm_call_log_time` (`create_time`),
  KEY `idx_llm_call_log_project` (`project_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='大模型调用统计表';

-- 9. 用户主页资料（社区展示用，和账号表分开，避免给已有 user 表加列）
CREATE TABLE IF NOT EXISTS `user_profile` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '资料ID',
  `user_id` BIGINT NOT NULL COMMENT '用户ID',
  `nickname` VARCHAR(50) NOT NULL DEFAULT '' COMMENT '昵称',
  `avatar` VARCHAR(255) NOT NULL DEFAULT '' COMMENT '头像地址',
  `bio` VARCHAR(200) NOT NULL DEFAULT '' COMMENT '个人简介',
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_user_profile_user` (`user_id`),
  CONSTRAINT `fk_user_profile_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户主页资料';

-- 10. 社区动态
CREATE TABLE IF NOT EXISTS `post` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '动态ID',
  `user_id` BIGINT NOT NULL COMMENT '发布者ID',
  `content` TEXT NOT NULL COMMENT '文字内容',
  `images_json` TEXT NOT NULL COMMENT '图片地址 JSON 数组',
  `like_count` INT NOT NULL DEFAULT 0 COMMENT '点赞数',
  `comment_count` INT NOT NULL DEFAULT 0 COMMENT '评论数',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '发布时间',
  PRIMARY KEY (`id`),
  KEY `idx_post_user` (`user_id`),
  KEY `idx_post_time` (`create_time`),
  CONSTRAINT `fk_post_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='社区动态';

-- 11. 动态点赞
CREATE TABLE IF NOT EXISTS `post_like` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '点赞ID',
  `post_id` BIGINT NOT NULL COMMENT '动态ID',
  `user_id` BIGINT NOT NULL COMMENT '用户ID',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '点赞时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_post_like_post_user` (`post_id`, `user_id`),
  KEY `idx_post_like_user` (`user_id`),
  CONSTRAINT `fk_post_like_post`
    FOREIGN KEY (`post_id`) REFERENCES `post` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_post_like_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='动态点赞';

-- 12. 动态评论
CREATE TABLE IF NOT EXISTS `post_comment` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '评论ID',
  `post_id` BIGINT NOT NULL COMMENT '动态ID',
  `user_id` BIGINT NOT NULL COMMENT '评论者ID',
  `content` VARCHAR(300) NOT NULL COMMENT '评论内容',
  `parent_id` BIGINT NOT NULL DEFAULT 0 COMMENT '所属根评论ID，0 表示直接评论动态',
  `reply_to_user_id` BIGINT NOT NULL DEFAULT 0 COMMENT '被回复用户ID',
  `reply_to_nickname` VARCHAR(50) NOT NULL DEFAULT '' COMMENT '被回复人昵称快照',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '评论时间',
  PRIMARY KEY (`id`),
  KEY `idx_post_comment_post` (`post_id`),
  KEY `idx_post_comment_user` (`user_id`),
  KEY `idx_post_comment_parent` (`parent_id`),
  CONSTRAINT `fk_post_comment_post`
    FOREIGN KEY (`post_id`) REFERENCES `post` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_post_comment_user`
    FOREIGN KEY (`user_id`) REFERENCES `user` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='动态评论';

-- 13. 关注关系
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

-- 14. 私信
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

-- 15. 短信验证码（演示用，不接真实短信）
CREATE TABLE IF NOT EXISTS `sms_code` (
  `id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '验证码ID',
  `phone` VARCHAR(20) NOT NULL COMMENT '手机号',
  `code` VARCHAR(6) NOT NULL COMMENT '6 位验证码',
  `expire_at` DATETIME NOT NULL COMMENT '过期时间',
  `used` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否已使用',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_sms_code_phone_id` (`phone`, `id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='短信验证码';

-- 16. 场馆预约（场馆来自高德，名称/地址/坐标冗余保存）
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

-- 17. 后台写操作日志（只在数据库留痕，不做展示）
CREATE TABLE IF NOT EXISTS `admin_log` (
  `id` INT AUTO_INCREMENT PRIMARY KEY,
  `admin_id` INT NOT NULL COMMENT '操作管理员ID',
  `action` VARCHAR(40) NOT NULL COMMENT '动作：disable_user/enable_user/delete_post/unpublish_plan',
  `target_type` VARCHAR(30) NOT NULL COMMENT '目标类型：user/post/plan',
  `target_id` INT NOT NULL COMMENT '目标ID',
  `detail` VARCHAR(255) DEFAULT '' COMMENT '补充说明',
  `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
  INDEX `idx_admin_log_create_time` (`create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='后台写操作日志';
