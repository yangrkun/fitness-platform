<script setup>
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

const isPrivacy = computed(() => route.params.doc === 'privacy')

const doc = computed(() =>
  isPrivacy.value
    ? {
        title: '隐私政策',
        lead: '本页用于说明这个演示项目会收集哪些信息、怎么使用，以及你可以怎么处理。当前为演示环境，未接入真实支付与短信服务。',
        sections: [
          {
            h: '一、我们收集的信息',
            items: [
              '账号信息：用户名、加密后的密码。密码使用不可逆哈希存储，任何情况下我们都无法还原你的明文密码。',
              '训练信息：你创建的健身项目、对话记录、训练计划与打卡记录。',
              '技术信息：为保证服务安全，记录登录时间、IP 归属地等最小必要日志。'
            ]
          },
          {
            h: '二、信息的使用方式',
            items: [
              '对话内容会作为上下文发送给你选择的大模型服务，用于生成回复与训练计划。',
              '训练数据会被汇总统计，用于展示你的本周进度，不会用于任何广告推送。',
              '当需要调用第三方模型服务时，只发送必要的对话文本，不发送账号密码。'
            ]
          },
          {
            h: '三、信息的存储与保护',
            items: [
              '数据存储在你自行部署的数据库中，演示环境不做异地备份。',
              '接口调用需要登录凭证，未登录无法读取任何训练数据。',
              '每类资源都会校验归属关系，你不能读取他人的对话与计划。'
            ]
          },
          {
            h: '四、你的权利',
            items: [
              '你可以随时删除自己创建的项目，删除后该项目下的对话与计划一并清除。',
              '你可以退出登录，清除本机保存的凭证。',
              '如需注销账号或导出数据，可通过项目仓库提交说明。'
            ]
          },
          {
            h: '五、未成年人与健康提示',
            items: [
              '本产品面向成年人提供健身参考，未成年人请在监护人指导下使用。',
              '所有训练建议由模型生成，不构成医疗建议。如有伤病、慢性疾病或孕期情况，请先咨询专业人士。'
            ]
          }
        ]
      }
    : {
        title: '用户协议',
        lead: '使用本产品即表示你理解：这是一个用于学习与演示的项目，训练建议由 AI 生成，需要你自己判断是否适合当前身体状况。',
        sections: [
          {
            h: '一、服务内容',
            items: [
              '提供基于大模型与知识库的健身问答、周训练计划生成、动作说明与打卡记录。',
              '演示环境中的课程价格、购买与支付流程均为界面演示，不产生真实交易。'
            ]
          },
          {
            h: '二、账号规则',
            items: [
              '一个账号对应一套独立的训练数据，请勿多人共用同一账号。',
              '不得使用自动化脚本批量注册、爬取数据或干扰服务运行。',
              '发现账号异常登录，请及时修改密码。'
            ]
          },
          {
            h: '三、内容规范',
            items: [
              '发布训练内容时应保证真实、可执行，不得发布危险动作指导。',
              '不得发布侵犯他人权益、虚假宣传或违反法律法规的内容。',
              '平台有权对违规内容做下架处理。'
            ]
          },
          {
            h: '四、健康与责任',
            items: [
              'AI 生成的训练建议仅供参考，执行前请评估自身健康状况。',
              '训练中如出现疼痛、眩晕、胸闷等不适，请立即停止并就医。',
              '因未遵循安全提示造成的损伤，需由使用者自行承担。'
            ]
          },
          {
            h: '五、协议变更',
            items: [
              '功能调整时本协议可能同步更新，继续使用视为接受更新后的条款。'
            ]
          }
        ]
      }
)
</script>

<template>
  <div class="legal-page">
    <header class="legal-top">
      <div class="container legal-top-inner">
        <button class="back" type="button" aria-label="返回" @click="router.back()">
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
            <path d="M11 4 6 9l5 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
          </svg>
        </button>
        <strong>{{ doc.title }}</strong>
        <span class="spacer" />
      </div>
    </header>

    <main class="container legal-body">
      <p class="lead">{{ doc.lead }}</p>
      <p class="updated">更新日期：2026 年 12 月</p>

      <section v-for="section in doc.sections" :key="section.h">
        <h2>{{ section.h }}</h2>
        <ul>
          <li v-for="(item, index) in section.items" :key="index">{{ item }}</li>
        </ul>
      </section>
    </main>
  </div>
</template>

<style scoped>
.legal-page {
  min-height: 100vh;
  padding-bottom: 48px;
}

.legal-top {
  position: sticky;
  top: 0;
  z-index: 10;
  background: rgba(244, 246, 240, 0.9);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(224, 231, 220, 0.7);
}

.legal-top-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 56px;
}

.legal-top-inner strong {
  font-size: 15px;
  font-weight: 800;
}

.back {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: #ffffff;
  color: var(--ink-2);
}

.spacer {
  width: 34px;
}

.legal-body {
  padding-top: 22px;
  max-width: 720px;
}

.lead {
  margin: 0 0 10px;
  color: var(--ink-2);
  font-size: 14px;
  line-height: 1.85;
}

.updated {
  margin: 0 0 26px;
  color: var(--muted);
  font-size: 12px;
}

.legal-body section {
  margin-bottom: 24px;
}

.legal-body h2 {
  margin: 0 0 10px;
  font-size: 15.5px;
  font-weight: 800;
  letter-spacing: -0.01em;
}

.legal-body ul {
  margin: 0;
  padding-left: 18px;
}

.legal-body li {
  margin-bottom: 8px;
  color: var(--ink-3);
  font-size: 13.5px;
  line-height: 1.85;
}
</style>