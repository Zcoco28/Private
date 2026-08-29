<script setup lang="ts">
import { ref } from 'vue'
import { ChatDotRound, Collection, DataAnalysis, Document, Menu, Plus, Setting, UserFilled } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import BrandMark from '../components/BrandMark.vue'
import { useAuthStore } from '../features/auth/store'

const emit = defineEmits<{ scrollToCreate: [] }>()
const router = useRouter()
const auth = useAuthStore()
const mobileMenuOpen = ref(false)

const futureMenus = [
  { label: '意图识别', icon: ChatDotRound },
  { label: '知识库', icon: Collection },
  { label: '反馈分析', icon: DataAnalysis },
  { label: '数据统计', icon: DataAnalysis },
  { label: '系统设置', icon: Setting },
]

function startNewTicket() {
  mobileMenuOpen.value = false
  emit('scrollToCreate')
}

async function logout() {
  auth.clearSession()
  await router.replace('/login')
}
</script>

<template>
  <div class="workspace-shell">
    <aside class="workspace-sidebar">
      <BrandMark class="workspace-sidebar__brand" />
      <nav class="workspace-nav" aria-label="主导航">
        <p class="workspace-nav__group">工单管理</p>
        <button type="button" class="workspace-nav__item workspace-nav__item--active">
          <el-icon><Document /></el-icon><span>工单列表</span>
        </button>
        <button type="button" class="workspace-nav__item" data-test="new-ticket" @click="startNewTicket">
          <el-icon><Plus /></el-icon><span>新建工单</span>
        </button>
        <div class="workspace-nav__divider" />
        <button v-for="item in futureMenus" :key="item.label" type="button" class="workspace-nav__item workspace-nav__item--future" disabled>
          <el-icon><component :is="item.icon" /></el-icon><span>{{ item.label }}</span><span class="workspace-nav__badge">开发中</span>
        </button>
      </nav>
    </aside>

    <div class="workspace-main">
      <header class="workspace-header">
        <button type="button" class="workspace-header__menu" aria-label="打开菜单" @click="mobileMenuOpen = true">
          <el-icon><Menu /></el-icon>
        </button>
        <BrandMark compact class="workspace-header__brand" />
        <div class="workspace-header__spacer" />
        <span class="workspace-presence"><i aria-hidden="true" />在线</span>
        <span class="workspace-user"><el-icon><UserFilled /></el-icon>客服专员</span>
        <el-button text class="workspace-logout" data-test="logout" @click="logout">退出登录</el-button>
      </header>
      <main class="workspace-content"><slot /></main>
    </div>

    <el-drawer v-model="mobileMenuOpen" title="菜单" direction="ltr" size="280px">
      <nav class="workspace-nav workspace-nav--drawer" aria-label="移动端主导航">
        <p class="workspace-nav__group">工单管理</p>
        <button type="button" class="workspace-nav__item workspace-nav__item--active" @click="mobileMenuOpen = false">
          <el-icon><Document /></el-icon><span>工单列表</span>
        </button>
        <button type="button" class="workspace-nav__item" @click="startNewTicket">
          <el-icon><Plus /></el-icon><span>新建工单</span>
        </button>
        <div class="workspace-nav__divider" />
        <button v-for="item in futureMenus" :key="item.label" type="button" class="workspace-nav__item workspace-nav__item--future" disabled>
          <el-icon><component :is="item.icon" /></el-icon><span>{{ item.label }}</span><span class="workspace-nav__badge">开发中</span>
        </button>
      </nav>
    </el-drawer>
  </div>
</template>

<style scoped>
.workspace-shell { background: var(--workspace-page-bg); color: var(--workspace-text); display: flex; min-height: 100vh; }
.workspace-sidebar { background: #fff; border-right: 1px solid var(--workspace-border); flex: 0 0 248px; min-height: 100vh; padding: 24px 14px; position: sticky; top: 0; }
.workspace-sidebar__brand { margin: 0 10px 30px; }
.workspace-main { min-width: 0; width: 100%; }
.workspace-header { align-items: center; background: rgb(255 255 255 / 88%); border-bottom: 1px solid var(--workspace-border); display: flex; gap: 14px; height: 68px; padding: 0 32px; position: sticky; top: 0; z-index: 5; backdrop-filter: blur(14px); }
.workspace-header__spacer { flex: 1; }.workspace-header__menu,.workspace-header__brand { display: none; }.workspace-header__menu { background: transparent; border: 0; color: var(--workspace-title); cursor: pointer; font-size: 22px; padding: 6px; }
.workspace-presence { align-items: center; color: var(--workspace-muted); display: inline-flex; font-size: 13px; gap: 6px; }.workspace-presence i { background: #34c759; border-radius: 50%; height: 7px; width: 7px; }.workspace-user { align-items: center; color: var(--workspace-title); display: inline-flex; font-size: 14px; gap: 6px; }.workspace-logout { color: var(--workspace-muted); }
.workspace-content { margin: 0 auto; max-width: 1440px; padding: 30px 32px 48px; }
.workspace-nav { display: grid; gap: 4px; }.workspace-nav__group { color: #8a98ad; font-size: 12px; font-weight: 600; letter-spacing: .08em; margin: 0 10px 8px; }.workspace-nav__item { align-items: center; background: transparent; border: 0; border-radius: 8px; color: #53627a; cursor: pointer; display: flex; font: inherit; font-size: 14px; gap: 10px; min-height: 42px; padding: 0 10px; text-align: left; width: 100%; }.workspace-nav__item:hover:not(:disabled) { background: #eff6ff; color: var(--workspace-primary); }.workspace-nav__item--active { background: #eaf3ff; color: var(--workspace-primary); font-weight: 600; }.workspace-nav__item--future { color: #98a3b4; cursor: not-allowed; }.workspace-nav__badge { background: #f2f4f7; border-radius: 999px; color: #98a3b4; font-size: 11px; margin-left: auto; padding: 2px 7px; }.workspace-nav__divider { background: var(--workspace-border); height: 1px; margin: 12px 10px; }
@media (max-width: 768px) { .workspace-sidebar { display: none; }.workspace-header { height: 60px; padding: 0 16px; }.workspace-header__menu,.workspace-header__brand { display: inline-flex; }.workspace-header__brand { margin-right: 2px; }.workspace-user { display: none; }.workspace-logout { margin-left: -6px; }.workspace-content { padding: 20px 16px 32px; } }
</style>
