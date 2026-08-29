<script setup lang="ts">
import { Service } from '@element-plus/icons-vue'

withDefaults(defineProps<{ compact?: boolean }>(), { compact: false })
</script>

<template>
  <div class="brand-mark" :class="{ 'brand-mark--compact': compact }">
    <span class="brand-mark__icon" aria-hidden="true"><el-icon><Service /></el-icon></span>
    <span v-if="!compact" class="brand-mark__name">智能客服工作台</span>
  </div>
</template>

<style scoped>
.brand-mark { align-items: center; color: var(--workspace-title); display: inline-flex; font-size: 18px; font-weight: 700; gap: 10px; line-height: 1.2; }
.brand-mark__icon { align-items: center; background: linear-gradient(135deg, #2f8cff, #2366e8); border-radius: 10px; color: #fff; display: inline-flex; font-size: 22px; height: 36px; justify-content: center; width: 36px; }
.brand-mark--compact .brand-mark__icon { border-radius: 8px; height: 32px; width: 32px; }
</style>
