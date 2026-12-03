<template>
  <div class="error load-error" role="alert">
    <span>{{ message }}</span>
    <button type="button" class="retry-button" @click="$emit('retry')">{{ t('common.retry') }}</button>
  </div>
</template>

<script setup>
import { useI18n } from '../composables/useI18n'

defineProps({
  message: {
    type: String,
    required: true
  }
})

defineEmits(['retry'])

const { t } = useI18n()
</script>

<style scoped>
.load-error {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
}

.retry-button {
  padding: 0.5rem 1rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  background: white;
  color: #0f172a;
  font-size: 0.875rem;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}

.retry-button:hover {
  background: #f1f5f9;
  border-color: #94a3b8;
}
</style>
