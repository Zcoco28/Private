<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import BrandMark from '../../components/BrandMark.vue'
import { getLoginErrorMessage, useAuthStore } from './store'

const router = useRouter()
const auth = useAuthStore()
const form = reactive({ username: '', password: '' })
const submitting = ref(false)
const error = ref('')

async function submit() {
  if (submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    await auth.login(form.username, form.password)
    await router.replace('/')
  } catch (loginError) {
    error.value = getLoginErrorMessage(loginError)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main class="login-page" aria-labelledby="login-heading">
    <section class="login-shell">
      <aside class="login-showcase" aria-label="智能客服工作台介绍">
        <BrandMark />
        <div class="showcase-copy">
          <p class="eyebrow">智能客服工作台</p>
          <h2>让每一次服务响应，都更从容。</h2>
          <p>集中处理客户诉求，让团队协作与服务进度一目了然。</p>
        </div>
        <div class="service-illustration" aria-hidden="true">
          <div class="illustration-window">
            <span class="window-title"></span><span class="window-title window-title--short"></span>
            <div class="illustration-row"><i></i><b></b></div>
            <div class="illustration-row"><i></i><b></b></div>
            <div class="illustration-row"><i></i><b></b></div>
          </div>
          <div class="illustration-chat"><span></span><span></span><span></span></div>
          <div class="illustration-badge">✓</div>
        </div>
        <ul class="capability-list" aria-label="产品能力">
          <li>智能分流</li><li>多渠道接入</li><li>服务可追踪</li><li>数据更清晰</li>
        </ul>
      </aside>

      <section class="login-panel" aria-label="登录表单">
        <div class="login-form-wrap">
          <p class="form-kicker">欢迎回来</p>
          <h1 id="login-heading">欢迎登录</h1>
          <p class="form-description">登录智能客服工作台，开始处理客户服务。</p>
          <el-alert v-if="error" :title="error" type="error" show-icon role="alert" class="notice" />
          <el-form label-position="top" @submit.prevent="submit">
            <el-form-item label="账号"><el-input v-model="form.username" data-test="username-input" name="username" autocomplete="username" required placeholder="请输入账号" /></el-form-item>
            <el-form-item label="密码"><el-input v-model="form.password" data-test="password-input" name="password" type="password" show-password autocomplete="current-password" required placeholder="请输入密码" /></el-form-item>
            <el-button data-test="login-submit" native-type="submit" type="primary" :loading="submitting" :disabled="submitting" :aria-busy="submitting" class="full-width">{{ submitting ? '登录中…' : '登录' }}</el-button>
          </el-form>
        </div>
      </section>
    </section>
  </main>
</template>

<style scoped>
.login-page { align-items: center; background: #f5f8fc; display: flex; justify-content: center; min-height: 100vh; padding: 32px; }
.login-shell { background: #fff; border: 1px solid #e5ebf3; border-radius: 24px; box-shadow: 0 20px 50px rgb(24 62 114 / 12%); display: grid; grid-template-columns: minmax(390px, 1.08fr) minmax(360px, .92fr); max-width: 1080px; min-height: 640px; overflow: hidden; width: 100%; }
.login-showcase { background: linear-gradient(145deg, #ecf5ff 0%, #dbeaff 100%); color: #172b4d; display: flex; flex-direction: column; padding: 48px; position: relative; }
.showcase-copy { margin-top: 70px; max-width: 400px; }
.eyebrow, .form-kicker { color: #2878f0; font-size: 14px; font-weight: 700; letter-spacing: .08em; margin: 0 0 12px; }
.showcase-copy h2 { font-size: clamp(30px, 3.1vw, 42px); letter-spacing: -.04em; line-height: 1.22; margin: 0 0 18px; }
.showcase-copy p:not(.eyebrow) { color: #60718d; line-height: 1.75; margin: 0; }
.service-illustration { height: 190px; margin: auto 0 28px; position: relative; }
.illustration-window { background: rgb(255 255 255 / 86%); border: 1px solid rgb(255 255 255 / 90%); border-radius: 16px; box-shadow: 0 14px 28px rgb(45 99 174 / 14%); display: grid; gap: 11px; left: 8%; padding: 18px; position: absolute; top: 4px; transform: rotate(-3deg); width: 73%; }
.window-title { background: #b7d2fa; border-radius: 99px; display: block; height: 8px; width: 48%; }.window-title--short { background: #d8e7fb; width: 28%; }
.illustration-row { align-items: center; display: flex; gap: 10px; }.illustration-row i { background: #78aaf1; border-radius: 50%; display: block; height: 17px; width: 17px; }.illustration-row b { background: #e0ecfc; border-radius: 99px; height: 9px; width: 65%; }
.illustration-chat { background: #2878f0; border-radius: 14px 14px 2px 14px; bottom: 4px; box-shadow: 0 11px 24px rgb(40 120 240 / 28%); display: flex; gap: 5px; padding: 14px; position: absolute; right: 4%; transform: rotate(5deg); }.illustration-chat span { background: #fff; border-radius: 50%; height: 6px; opacity: .9; width: 6px; }
.illustration-badge { align-items: center; background: #54be86; border: 4px solid #eff9f3; border-radius: 50%; color: #fff; display: flex; font-weight: 800; height: 38px; justify-content: center; position: absolute; right: 30%; top: 8px; width: 38px; }
.capability-list { display: flex; flex-wrap: wrap; gap: 10px; list-style: none; margin: 0; padding: 0; }.capability-list li { background: rgb(255 255 255 / 64%); border: 1px solid rgb(255 255 255 / 86%); border-radius: 999px; color: #436184; font-size: 13px; font-weight: 600; padding: 7px 12px; }
.login-panel { align-items: center; display: flex; padding: 48px; }.login-form-wrap { margin: auto; max-width: 360px; width: 100%; }.login-form-wrap h1 { color: #172b4d; font-size: 32px; letter-spacing: -.03em; margin: 0; }.form-description { color: #71809a; font-size: 14px; line-height: 1.65; margin: 12px 0 30px; }.notice { margin-bottom: 16px; }.full-width { height: 44px; width: 100%; }
@media (max-width: 815px) { .login-shell { display: block; min-height: 0; }.login-showcase { background: #ecf5ff; padding: 26px 28px; }.showcase-copy, .service-illustration, .capability-list { display: none; }.login-panel { padding: 36px 28px 40px; } }
@media (max-width: 760px) { .login-page { padding: 16px; } }
</style>
