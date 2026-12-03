<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="filters-note">{{ t('restocking.filtersNote') }}</div>

    <!-- Full-page states are only for the first load; later reloads keep the slider mounted -->
    <div v-if="initialLoading" class="loading">{{ t('common.loading') }}</div>
    <!-- Without a first result there is no slider to move, so offer an explicit retry -->
    <div v-else-if="!recommendations" class="error">
      {{ t('restocking.loadError') }}
      <button type="button" class="retry-button" @click="loadInitial">{{ t('restocking.retry') }}</button>
    </div>
    <div v-else>
      <div class="card">
        <div class="budget-header">
          <label class="budget-label" for="restocking-budget">{{ t('restocking.budgetLabel') }}</label>
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
        <input
          id="restocking-budget"
          class="budget-slider"
          type="range"
          min="0"
          :max="sliderMax"
          :step="SLIDER_STEP"
          :value="budget"
          :disabled="submitting"
          @input="onBudgetInput"
        />
        <div class="budget-range">
          <span>{{ formatMoney(0) }}</span>
          <span>{{ formatMoney(sliderMax) }}</span>
        </div>
      </div>

      <div v-if="loadFailed" class="error">{{ t('restocking.loadError') }}</div>

      <!-- These figures describe the recommendations on screen, which can briefly lag the slider -->
      <div class="stats-grid" :class="{ refreshing: isRefreshing }">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.budget) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.orderCost') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.total_cost) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(recommendations.remaining_budget) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.longestLeadTime') }}</div>
          <div class="stat-value">
            {{ longestLeadTime === null ? '-' : t('restocking.days', { count: longestLeadTime }) }}
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommended') }} ({{ items.length }})</h3>
          <button type="button" class="place-order-button" :disabled="orderDisabled" @click="placeOrder">
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submittedOrder" class="success-message" role="status">
          <span>{{ t('restocking.success', { number: submittedOrder.order_number }) }}</span>
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>
        <div v-if="submitError" class="error" role="alert">
          {{ t('restocking.submitError') }}<span v-if="submitError.detail">: {{ submitError.detail }}</span>
        </div>

        <div v-if="items.length === 0" class="empty-state">{{ t('restocking.empty') }}</div>
        <div v-else class="table-container" :class="{ refreshing: isRefreshing }">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.item') }}</th>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.currentDemand') }}</th>
                <th>{{ t('restocking.table.forecast') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in items" :key="item.sku">
                <td>{{ translateProductName(item.name) }}</td>
                <td><strong>{{ item.sku }}</strong></td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td>{{ item.current_demand }}</td>
                <td>{{ item.forecasted_demand }}</td>
                <td>
                  <strong>{{ item.quantity }}</strong>
                  <!-- The budget ran short of covering this item's full demand growth -->
                  <div v-if="item.quantity < item.needed_quantity" class="partial-note">
                    {{ t('restocking.partial', { quantity: item.quantity, needed: item.needed_quantity }) }}
                  </div>
                </td>
                <td>{{ formatMoney(item.unit_cost) }}</td>
                <td><strong>{{ formatMoney(item.line_total) }}</strong></td>
                <td>{{ t('restocking.days', { count: item.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

// Slider granularity in USD (the API's currency, regardless of display currency)
const SLIDER_STEP = 100
// Quiet period after the last slider movement before recommendations are requested
const DEBOUNCE_MS = 300

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, translateProductName } = useI18n()

    const budget = ref(0)
    const sliderMax = ref(0)
    const recommendations = ref(null)
    const initialLoading = ref(true)
    const loadFailed = ref(false)
    // True from a slider movement until the debounced request is actually sent
    const reloadPending = ref(false)
    const fetching = ref(false)
    const submitting = ref(false)
    const submittedOrder = ref(null)
    const submitError = ref(null)

    let debounceTimer = null
    // Sequence number of the newest request; responses carrying an older one are discarded
    let latestRequestId = 0
    let isUnmounted = false

    const items = computed(() => recommendations.value?.items ?? [])

    const longestLeadTime = computed(() => {
      if (items.value.length === 0) return null
      return Math.max(...items.value.map(item => item.lead_time_days))
    })

    const isRefreshing = computed(() => reloadPending.value || fetching.value)

    // Ordering is blocked when:
    // - a reload is pending or in flight, or the shown recommendations are for a different
    //   budget than the slider (e.g. the last reload failed), so the user never orders
    //   something other than what they see
    // - a submission is already running (prevents duplicate orders)
    // - there is nothing to order
    // - this budget was just ordered; moving the slider unlocks the button again
    const orderDisabled = computed(() =>
      isRefreshing.value ||
      !recommendations.value ||
      recommendations.value.budget !== budget.value ||
      submitting.value ||
      items.value.length === 0 ||
      submittedOrder.value !== null
    )

    const formatMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    const loadRecommendations = async () => {
      const requestId = ++latestRequestId
      reloadPending.value = false
      fetching.value = true
      try {
        const data = await api.getRestockingRecommendations(budget.value)
        // Responses can arrive out of order; only the newest request may update the view
        if (requestId !== latestRequestId) return
        recommendations.value = data
        loadFailed.value = false
      } catch (err) {
        if (requestId !== latestRequestId) return
        console.error('Failed to load recommendations:', err)
        loadFailed.value = true
      } finally {
        // A superseded request must not clear the flag while a newer one is still running
        if (requestId === latestRequestId) fetching.value = false
      }
    }

    const loadInitial = async () => {
      // Reset so a retry shows the loading state instead of the previous error
      initialLoading.value = true
      loadFailed.value = false
      try {
        // The slider range depends on max_budget, which only the API knows,
        // so ask with a zero budget first and then load at the halfway point
        const { max_budget: maxBudget } = await api.getRestockingRecommendations(0)
        if (isUnmounted) return
        // Round up to a whole step so the top of the slider still covers all demand growth
        sliderMax.value = Math.ceil(maxBudget / SLIDER_STEP) * SLIDER_STEP
        budget.value = Math.round(sliderMax.value / 2 / SLIDER_STEP) * SLIDER_STEP
        await loadRecommendations()
      } catch (err) {
        console.error('Failed to load recommendations:', err)
        loadFailed.value = true
      } finally {
        initialLoading.value = false
      }
    }

    const onBudgetInput = (event) => {
      budget.value = Number(event.target.value)
      // A new budget is a new potential order, so earlier submit results no longer apply
      submittedOrder.value = null
      submitError.value = null

      // Invalidate any in-flight request right away: its budget is already outdated
      latestRequestId++
      fetching.value = false

      // Debounce: restart the timer on every movement so only the resting value is requested
      reloadPending.value = true
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(loadRecommendations, DEBOUNCE_MS)
    }

    const placeOrder = async () => {
      if (orderDisabled.value) return
      submitting.value = true
      submitError.value = null
      try {
        // Submit the budget behind the recommendations on screen
        submittedOrder.value = await api.createRestockingOrder(recommendations.value.budget)
      } catch (err) {
        console.error('Failed to place order:', err)
        const detail = err.response?.data?.detail
        // Validation errors return a list rather than a message, so only show plain strings
        submitError.value = { detail: typeof detail === 'string' ? detail : '' }
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadInitial)

    // Cancel the pending debounce and ignore late responses once the view is gone
    onUnmounted(() => {
      isUnmounted = true
      clearTimeout(debounceTimer)
      latestRequestId++
    })

    return {
      t,
      translateProductName,
      SLIDER_STEP,
      budget,
      sliderMax,
      recommendations,
      items,
      initialLoading,
      loadFailed,
      isRefreshing,
      longestLeadTime,
      orderDisabled,
      submitting,
      submittedOrder,
      submitError,
      formatMoney,
      onBudgetInput,
      loadInitial,
      placeOrder
    }
  }
}
</script>

<style scoped>
.filters-note {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  color: #64748b;
  font-size: 0.875rem;
  padding: 0.75rem 1rem;
  margin-bottom: 1.25rem;
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 1rem;
  margin-bottom: 0.875rem;
}

.budget-label {
  color: #64748b;
  font-size: 0.875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.budget-value {
  color: #0f172a;
  font-size: 1.5rem;
  font-weight: 700;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.budget-slider:disabled {
  cursor: not-allowed;
}

.budget-range {
  display: flex;
  justify-content: space-between;
  color: #64748b;
  font-size: 0.813rem;
  margin-top: 0.375rem;
}

/* Dim outdated figures while new ones are on the way, without changing layout */
.refreshing {
  opacity: 0.6;
}

.place-order-button {
  background: #2563eb;
  border: none;
  border-radius: 6px;
  color: white;
  cursor: pointer;
  font-family: inherit;
  font-size: 0.875rem;
  font-weight: 600;
  padding: 0.625rem 1.25rem;
}

.place-order-button:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-button:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-message {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  background: #d1fae5;
  border: 1px solid #a7f3d0;
  border-radius: 8px;
  color: #065f46;
  font-size: 0.938rem;
  padding: 1rem;
  margin-bottom: 1rem;
}

.success-message a {
  color: #065f46;
  font-weight: 600;
}

.retry-button {
  background: white;
  border: 1px solid currentColor;
  border-radius: 6px;
  color: inherit;
  cursor: pointer;
  font-family: inherit;
  font-weight: 600;
  margin-left: 0.75rem;
  padding: 0.25rem 0.75rem;
}

.empty-state {
  text-align: center;
  color: #64748b;
  font-size: 0.938rem;
  padding: 2rem;
}

.partial-note {
  color: #92400e;
  font-size: 0.75rem;
}
</style>
