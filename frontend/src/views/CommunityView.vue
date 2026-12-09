<script setup>
// P2 会在这里接入真实的动态流、发布与点赞。当前先给出结构与空态，避免做出假数据。
const upcoming = [
  { title: '发布动态', desc: '训练打卡、体重变化、动作心得，带图发出来' },
  { title: '训练方案', desc: '把一套动作整理成可跟练的方案，可免费或标价' },
  { title: '关注与私信', desc: '关注同目标的训练者，互相问一句怎么练' }
]
</script>

<template>
  <div class="community-page">
    <header class="community-top">
      <div class="container">
        <p class="eyebrow">COMMUNITY</p>
        <h1>社区</h1>
      </div>
    </header>

    <main class="container">
      <section class="notice-card">
        <span class="badge">正在建设</span>
        <h2>这里会是一条训练动态流</h2>
        <p>
          社区的骨架已经就位，内容流、发布入口与关注关系会在下一阶段接入。
          现在先把结构定下来，避免上线时再拆页面。
        </p>
      </section>

      <ul class="upcoming">
        <li v-for="item in upcoming" :key="item.title">
          <strong>{{ item.title }}</strong>
          <span>{{ item.desc }}</span>
        </li>
      </ul>

      <p class="footnote">如果你现在就想看训练数据，回首页或「我的」都能看到本周进度。</p>
    </main>
  </div>
</template>

<style scoped>
.community-page {
  min-height: 100vh;
  padding-bottom: 24px;
}

.community-top {
  padding: 26px 0 14px;
}

.community-top h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 800;
  letter-spacing: -0.035em;
}

.notice-card {
  padding: 22px;
  border: 1px solid var(--line);
  border-radius: 22px;
  background: #ffffff;
  box-shadow: var(--shadow-sm);
}

.badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--lime-soft);
  color: var(--brand-deep);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.notice-card h2 {
  margin: 12px 0 8px;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.02em;
}

.notice-card p {
  margin: 0;
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.8;
}

.upcoming {
  display: grid;
  gap: 10px;
  margin: 14px 0 0;
  padding: 0;
  list-style: none;
}

.upcoming li {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 15px 16px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.7);
}

.upcoming strong {
  font-size: 14px;
  font-weight: 800;
}

.upcoming span {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.65;
}

.footnote {
  margin: 18px 0 0;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}
</style>