<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" role="dialog" aria-modal="true" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">
              {{ t(mode === 'view' ? 'purchaseOrder.viewTitle' : 'purchaseOrder.createTitle') }}
            </h3>
            <button type="button" class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-header">
              <div class="item-title-section">
                <h4 class="item-name">{{ translateProductName(backlogItem.item_name) }}</h4>
                <div class="item-meta">
                  {{ t('purchaseOrder.sku') }}: {{ backlogItem.item_sku }}
                  <span class="separator">|</span>
                  {{ t('purchaseOrder.orderId') }}: {{ backlogItem.order_id }}
                </div>
              </div>
              <span class="priority-badge" :class="backlogItem.priority">
                {{ t(`priority.${backlogItem.priority}`) }}
              </span>
            </div>

            <div class="shortage-summary">
              <div class="summary-card">
                <div class="summary-label">{{ t('purchaseOrder.quantityNeeded') }}</div>
                <div class="summary-value">{{ backlogItem.quantity_needed }}</div>
              </div>
              <div class="summary-card">
                <div class="summary-label">{{ t('purchaseOrder.quantityAvailable') }}</div>
                <div class="summary-value">{{ backlogItem.quantity_available }}</div>
              </div>
              <div class="summary-card danger">
                <div class="summary-label">{{ t('purchaseOrder.shortage') }}</div>
                <div class="summary-value">{{ shortage }}</div>
              </div>
              <div class="summary-card">
                <div class="summary-label">{{ t('purchaseOrder.daysDelayed') }}</div>
                <div class="summary-value">{{ backlogItem.days_delayed }}</div>
              </div>
            </div>

            <!-- Create mode -->
            <form v-if="mode === 'create'" :id="formId" class="po-form" novalidate @submit.prevent="submit">
              <label class="form-field full">
                <span class="field-label">{{ t('purchaseOrder.supplierName') }}</span>
                <input v-model="form.supplierName" type="text" :disabled="submitting" required />
              </label>

              <label class="form-field">
                <span class="field-label">{{ t('purchaseOrder.quantity') }}</span>
                <input v-model="form.quantity" type="number" min="1" step="1" :disabled="submitting" required />
              </label>

              <label class="form-field">
                <span class="field-label">{{ t('purchaseOrder.unitCostUsd') }}</span>
                <input v-model="form.unitCost" type="number" min="0.01" step="0.01" :disabled="submitting" required />
                <span v-if="showConversionHint" class="field-hint">
                  {{ t('purchaseOrder.convertedUnitCost', { amount: formatMoney(Number(form.unitCost)) }) }}
                </span>
              </label>

              <label class="form-field">
                <span class="field-label">{{ t('purchaseOrder.expectedDeliveryDate') }}</span>
                <input v-model="form.expectedDeliveryDate" type="date" :disabled="submitting" required />
              </label>

              <div class="form-field">
                <span class="field-label">{{ t('purchaseOrder.totalCost') }}</span>
                <div class="total-value">{{ estimatedTotal === null ? '-' : formatMoney(estimatedTotal) }}</div>
              </div>

              <label class="form-field full">
                <span class="field-label">{{ t('purchaseOrder.notes') }}</span>
                <textarea v-model="form.notes" rows="3" :disabled="submitting"></textarea>
              </label>

              <div v-if="submitError" class="error-message full" role="alert">{{ submitError }}</div>
            </form>

            <!-- View mode -->
            <template v-else>
              <div v-if="loading" class="state-message">{{ t('common.loading') }}</div>
              <div v-else-if="loadError" class="error-message" role="alert">{{ loadError }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                  <div class="info-value">
                    <span class="badge info">{{ translateStatus(purchaseOrder.status) }}</span>
                  </div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.supplierName') }}</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                  <div class="info-value">{{ purchaseOrder.quantity }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.totalCost') }}</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.quantity * purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.expectedDeliveryDate') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.createdDate') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                </div>
                <div class="info-item full">
                  <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                  <div class="info-value notes">{{ purchaseOrder.notes || t('purchaseOrder.noNotes') }}</div>
                </div>
              </div>
            </template>
          </div>

          <div class="modal-footer">
            <button type="button" class="btn-secondary" @click="close">
              {{ t(mode === 'create' ? 'common.cancel' : 'common.close') }}
            </button>
            <!-- The button sits outside the form element, so it is linked back by id -->
            <button
              v-if="mode === 'create'"
              type="submit"
              class="btn-primary"
              :form="formId"
              :disabled="!isValid || submitting"
            >
              {{ t(submitting ? 'purchaseOrder.submitting' : 'purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const props = defineProps({
  isOpen: {
    type: Boolean,
    default: false
  },
  backlogItem: {
    type: Object,
    default: null
  },
  mode: {
    type: String,
    default: 'create',
    validator: (value) => ['create', 'view'].includes(value)
  }
})

const emit = defineEmits(['close', 'po-created'])

const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

const formId = 'purchase-order-form'

const form = reactive({
  supplierName: '',
  quantity: '',
  unitCost: '',
  expectedDeliveryDate: '',
  notes: ''
})
const submitting = ref(false)
const submitError = ref(null)
const purchaseOrder = ref(null)
const loading = ref(false)
const loadError = ref(null)

// Incremented every time the modal opens, closes or switches item. A request
// remembers the value it started with, and its result is only applied to the
// modal if the value is unchanged when the response arrives.
let session = 0

const shortage = computed(() => {
  if (!props.backlogItem) return 0
  return Math.max(props.backlogItem.quantity_needed - props.backlogItem.quantity_available, 0)
})

// Parses the leading YYYY-MM-DD as a local calendar date. new Date('YYYY-MM-DD')
// would read it as UTC midnight, which displays as the previous day west of UTC.
// Returns null for malformed or impossible dates (e.g. 2026-02-31).
const parseDate = (value) => {
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:$|T)/.exec(value || '')
  if (!match) return null
  const [year, month, day] = match.slice(1).map(Number)
  const date = new Date(year, month - 1, day)
  // Date silently rolls out-of-range parts over, so compare them back
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null
  return date
}

const formatDate = (value) => {
  const date = parseDate(value)
  if (!date) return t('purchaseOrder.notAvailable')
  return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  })
}

// Takes a USD amount (the API's currency) and converts it to the display currency
const formatMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

const quantityValid = computed(() => {
  const quantity = Number(form.quantity)
  return Number.isInteger(quantity) && quantity > 0
})

const unitCostValid = computed(() => {
  const cost = Number(form.unitCost)
  return Number.isFinite(cost) && cost > 0
})

const isValid = computed(() =>
  form.supplierName.trim() !== '' &&
  quantityValid.value &&
  unitCostValid.value &&
  parseDate(form.expectedDeliveryDate) !== null
)

// Unit cost is always typed in USD, so other display currencies get a converted preview
const showConversionHint = computed(() => currentCurrency.value !== 'USD' && unitCostValid.value)

const estimatedTotal = computed(() =>
  quantityValid.value && unitCostValid.value
    ? Number(form.quantity) * Number(form.unitCost)
    : null
)

const translateStatus = (status) => {
  const key = `purchaseOrder.statuses.${String(status).toLowerCase()}`
  const translated = t(key)
  // t() returns the key itself when there is no entry; show the raw status then
  return translated === key ? status : translated
}

const getSubmitErrorMessage = (err) => {
  const status = err.response?.status
  const detail = err.response?.data?.detail
  if (status === 404) return t('purchaseOrder.errors.itemNotFound')
  if (status === 409) return t('purchaseOrder.errors.duplicate')
  // 422 responses carry an array of { loc, msg } validation entries
  if (status === 422 && Array.isArray(detail)) {
    const messages = detail.map(entry => `${entry.loc?.[entry.loc.length - 1]}: ${entry.msg}`)
    return `${t('purchaseOrder.errors.validation')} ${messages.join('; ')}`
  }
  return t('purchaseOrder.errors.createFailed')
}

const resetState = () => {
  form.supplierName = ''
  form.quantity = shortage.value > 0 ? shortage.value : ''
  form.unitCost = ''
  form.expectedDeliveryDate = ''
  form.notes = ''
  submitting.value = false
  submitError.value = null
  purchaseOrder.value = null
  loading.value = false
  loadError.value = null
}

const loadPurchaseOrder = async (backlogItemId) => {
  const startedIn = session
  loading.value = true
  try {
    const result = await api.getPurchaseOrderByBacklogItem(backlogItemId)
    if (startedIn !== session) return
    purchaseOrder.value = result
  } catch (err) {
    if (startedIn !== session) return
    console.error(err)
    loadError.value = t(err.response?.status === 404
      ? 'purchaseOrder.errors.notFound'
      : 'purchaseOrder.errors.loadFailed')
  } finally {
    if (startedIn === session) loading.value = false
  }
}

const submit = async () => {
  // Pressing Enter in a field submits the form even while the button is disabled
  if (!isValid.value || submitting.value) return

  const startedIn = session
  submitting.value = true
  submitError.value = null
  try {
    const created = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplierName.trim(),
      quantity: Number(form.quantity),
      unit_cost: Number(form.unitCost),
      expected_delivery_date: form.expectedDeliveryDate,
      notes: form.notes.trim() || null
    })
    // Emitted even if the modal has since been closed: the order exists on the
    // server, so the parent still needs to update that backlog row
    emit('po-created', created)
  } catch (err) {
    console.error(err)
    if (startedIn === session) submitError.value = getSubmitErrorMessage(err)
  } finally {
    if (startedIn === session) submitting.value = false
  }
}

// The item id is watched rather than the object, so that updating fields on the
// open backlog item does not wipe what the user has typed
watch(
  () => [props.isOpen, props.backlogItem?.id, props.mode],
  () => {
    session++
    // Keep the contents intact on close so they don't change during the fade-out
    if (!props.isOpen || !props.backlogItem) return
    resetState()
    if (props.mode === 'view') loadPurchaseOrder(props.backlogItem.id)
  },
  { immediate: true }
)

const close = () => {
  emit('close')
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 700px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem 2rem;
}

.item-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-bottom: 1.25rem;
}

.item-title-section {
  min-width: 0;
}

.item-name {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  margin: 0 0 0.375rem 0;
}

.item-meta {
  font-size: 0.875rem;
  color: #64748b;
}

.separator {
  margin: 0 0.5rem;
  color: #cbd5e1;
}

.priority-badge {
  padding: 0.375rem 0.875rem;
  border-radius: 6px;
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
  flex-shrink: 0;
}

.priority-badge.high {
  background: #fecaca;
  color: #991b1b;
}

.priority-badge.medium {
  background: #fed7aa;
  color: #92400e;
}

.priority-badge.low {
  background: #dbeafe;
  color: #1e40af;
}

.shortage-summary {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 0.75rem;
  margin-bottom: 1.5rem;
}

.summary-card {
  padding: 0.875rem;
  border-radius: 8px;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
}

.summary-card.danger {
  border-color: #fecaca;
  background: #fef2f2;
}

.summary-label,
.field-label,
.info-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.summary-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
  margin-top: 0.25rem;
}

.summary-card.danger .summary-value {
  color: #dc2626;
}

.po-form,
.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.full {
  grid-column: 1 / -1;
}

.form-field,
.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
  min-width: 0;
}

.form-field input,
.form-field textarea {
  width: 100%;
  padding: 0.625rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-family: inherit;
  font-size: 0.875rem;
  color: #0f172a;
  background: white;
}

.form-field textarea {
  resize: vertical;
}

.form-field input:focus,
.form-field textarea:focus {
  outline: none;
  border-color: #3b82f6;
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.form-field input:disabled,
.form-field textarea:disabled {
  background: #f1f5f9;
  color: #64748b;
}

.field-hint {
  font-size: 0.75rem;
  color: #64748b;
}

.total-value {
  padding: 0.625rem 0;
  font-size: 1rem;
  font-weight: 700;
  color: #0f172a;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
  overflow-wrap: anywhere;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.notes {
  white-space: pre-wrap;
}

.state-message {
  text-align: center;
  padding: 2rem;
  color: #64748b;
}

.error-message {
  padding: 0.75rem 1rem;
  border: 1px solid #fecaca;
  border-radius: 8px;
  background: #fef2f2;
  color: #991b1b;
  font-size: 0.875rem;
}

.modal-footer {
  padding: 1.25rem 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #3b82f6;
  border: 1px solid #3b82f6;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #2563eb;
  border-color: #2563eb;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 600px) {
  .shortage-summary {
    grid-template-columns: repeat(2, 1fr);
  }

  .po-form,
  .info-grid {
    grid-template-columns: 1fr;
  }
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
