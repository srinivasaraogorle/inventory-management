<template>
  <div class="orders">
    <div class="page-header">
      <h2>{{ t('orders.title') }}</h2>
      <p>{{ t('orders.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <LoadError v-else-if="error" :message="t('orders.loadError')" @retry="loadOrders" />
    <div v-else class="stats-grid">
      <div class="stat-card success">
        <div class="stat-label">{{ t('status.delivered') }}</div>
        <div class="stat-value">{{ getOrdersByStatus('Delivered').length }}</div>
      </div>
      <div class="stat-card info">
        <div class="stat-label">{{ t('status.shipped') }}</div>
        <div class="stat-value">{{ getOrdersByStatus('Shipped').length }}</div>
      </div>
      <div class="stat-card warning">
        <div class="stat-label">{{ t('status.processing') }}</div>
        <div class="stat-value">{{ getOrdersByStatus('Processing').length }}</div>
      </div>
      <div class="stat-card danger">
        <div class="stat-label">{{ t('status.backordered') }}</div>
        <div class="stat-value">{{ getOrdersByStatus('Backordered').length }}</div>
      </div>
    </div>

    <!-- Restocking orders have their own load and error states: they ignore the global
         filters and stay visible whatever happens to the filtered orders below -->
    <div class="card">
      <div class="card-header">
        <h3 class="card-title">
          {{ t('orders.submitted.title') }}
          <span v-if="!submittedLoading && !submittedError">({{ submittedOrders.length }})</span>
        </h3>
      </div>
      <div v-if="submittedLoading" class="loading">{{ t('common.loading') }}</div>
      <div v-else-if="submittedError" class="error">{{ t('orders.submitted.loadError') }}</div>
      <div v-else-if="submittedOrders.length === 0" class="empty-state">{{ t('orders.submitted.empty') }}</div>
      <div v-else class="table-container">
        <table class="orders-table submitted-table">
          <thead>
            <tr>
              <th class="col-order-number">{{ t('orders.table.orderNumber') }}</th>
              <th class="col-date">{{ t('orders.table.orderDate') }}</th>
              <th>{{ t('orders.table.items') }}</th>
              <th class="col-value">{{ t('orders.table.totalValue') }}</th>
              <th class="col-lead-time">{{ t('orders.submitted.leadTime') }}</th>
              <th class="col-date">{{ t('orders.table.expectedDelivery') }}</th>
              <th class="col-status">{{ t('orders.table.status') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in submittedOrders" :key="order.id">
              <td class="col-order-number">
                <strong>{{ order.order_number }}</strong>
              </td>
              <td class="col-date">{{ formatDate(order.order_date) }}</td>
              <td>
                <details class="items-details">
                  <summary class="items-summary">
                    {{ formatItemCount(order.items.length) }}
                  </summary>
                  <div class="items-dropdown">
                    <div v-for="item in order.items" :key="item.sku" class="item-entry">
                      <span class="item-name">{{ translateProductName(item.name) }}</span>
                      <span class="item-meta">{{ t('orders.quantity') }}: {{ item.quantity }}</span>
                      <span class="item-meta"
                        >{{ t('restocking.table.unitCost') }}: {{ formatMoney(item.unit_cost) }}</span
                      >
                      <span class="item-meta"
                        >{{ t('orders.submitted.leadTime') }}:
                        {{ t('restocking.days', { count: item.lead_time_days }) }}</span
                      >
                      <span class="item-meta"
                        >{{ t('orders.table.expectedDelivery') }}: {{ formatDate(item.expected_delivery) }}</span
                      >
                    </div>
                  </div>
                </details>
              </td>
              <td class="col-value">
                <strong>{{ formatMoney(order.total_cost) }}</strong>
              </td>
              <td class="col-lead-time">{{ t('restocking.days', { count: order.lead_time_days }) }}</td>
              <td class="col-date">{{ formatDate(order.expected_delivery) }}</td>
              <td class="col-status">
                <span :class="['badge', getOrderStatusClass(order.status)]">
                  {{ t(`status.${order.status.toLowerCase()}`) }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="!loading && !error" class="card">
      <div class="card-header">
        <h3 class="card-title">{{ t('orders.allOrders') }} ({{ orders.length }})</h3>
      </div>
      <div class="table-container">
        <table class="orders-table">
          <thead>
            <tr>
              <th class="col-order-number">{{ t('orders.table.orderNumber') }}</th>
              <th class="col-customer">{{ t('orders.table.customer') }}</th>
              <th class="col-items">{{ t('orders.table.items') }}</th>
              <th class="col-status">{{ t('orders.table.status') }}</th>
              <th class="col-date">{{ t('orders.table.orderDate') }}</th>
              <th class="col-date">{{ t('orders.table.expectedDelivery') }}</th>
              <th class="col-value">{{ t('orders.table.totalValue') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="order in orders" :key="order.id">
              <td class="col-order-number">
                <strong>{{ order.order_number }}</strong>
              </td>
              <td class="col-customer">{{ translateCustomerName(order.customer) }}</td>
              <td class="col-items">
                <details class="items-details">
                  <summary class="items-summary">
                    {{ formatItemCount(order.items.length) }}
                  </summary>
                  <div class="items-dropdown">
                    <div v-for="item in order.items" :key="item.key" class="item-entry">
                      <span class="item-name">{{ translateProductName(item.name) }}</span>
                      <span class="item-meta"
                        >{{ t('orders.quantity') }}: {{ item.quantity }} @ {{ formatMoney(item.unit_price) }}</span
                      >
                    </div>
                  </div>
                </details>
              </td>
              <td class="col-status">
                <span :class="['badge', getOrderStatusClass(order.status)]">
                  {{ t(`status.${order.status.toLowerCase()}`) }}
                </span>
              </td>
              <td class="col-date">{{ formatDate(order.order_date) }}</td>
              <td class="col-date">{{ formatDate(order.expected_delivery) }}</td>
              <td class="col-value">
                <strong>{{ formatMoney(order.total_value) }}</strong>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, onMounted, watch } from 'vue'
import { api } from '../api'
import { useFilters } from '../composables/useFilters'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'
import { useLatestLoad } from '../composables/useLatestLoad'
import LoadError from '../components/LoadError.vue'

export default {
  name: 'Orders',
  components: {
    LoadError
  },
  setup() {
    const { t, currentCurrency, translateProductName, translateCustomerName } = useI18n()

    const orders = ref([])
    const submittedOrders = ref([])
    const submittedLoading = ref(true)
    const submittedError = ref(false)

    // Use shared filters
    const { selectedPeriod, selectedLocation, selectedCategory, selectedStatus, getCurrentFilters } = useFilters()

    // Line items have no id and one order can list the same SKU twice, so the key adds
    // how many times that SKU has appeared so far
    const withItemKeys = (items) => {
      const seen = {}
      return items.map((item) => {
        seen[item.sku] = (seen[item.sku] || 0) + 1
        return { ...item, key: `${item.sku}-${seen[item.sku]}` }
      })
    }

    const {
      loading,
      error,
      load: loadOrders
    } = useLatestLoad(
      () => api.getOrders(getCurrentFilters()),
      (fetchedOrders) => {
        // Sort orders by order_date (earliest first)
        orders.value = fetchedOrders
          .sort((a, b) => new Date(a.order_date) - new Date(b.order_date))
          .map((order) => ({ ...order, items: withItemKeys(order.items) }))
      }
    )

    // t() has no plural support, so a count of exactly one needs its own key
    const formatItemCount = (count) => t(count === 1 ? 'orders.itemsCountOne' : 'orders.itemsCount', { count })

    // Loaded once on mount and deliberately left out of the filter watcher:
    // the restocking orders endpoint takes no filters. The API returns newest first.
    const loadSubmittedOrders = async () => {
      try {
        submittedOrders.value = await api.getRestockingOrders()
      } catch (err) {
        // Kept separate from `error` so a failure here only affects this card
        console.error('Failed to load submitted orders:', err)
        submittedError.value = true
      } finally {
        submittedLoading.value = false
      }
    }

    const formatMoney = (amount) => formatCurrencyWithDecimals(amount, currentCurrency.value, 2)

    // Watch for filter changes and reload data
    watch([selectedPeriod, selectedLocation, selectedCategory, selectedStatus], () => {
      loadOrders()
    })

    const getOrdersByStatus = (status) => {
      return orders.value.filter((order) => order.status === status)
    }

    const getOrderStatusClass = (status) => {
      const statusMap = {
        Delivered: 'success',
        Shipped: 'info',
        Processing: 'warning',
        Backordered: 'danger',
        Submitted: 'info'
      }
      return statusMap[status] || 'info'
    }

    const formatDate = (dateString) => {
      const { currentLocale } = useI18n()
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      const date = new Date(dateString)
      // Show a placeholder rather than "Invalid Date" for missing or malformed values
      if (!dateString || isNaN(date.getTime())) return '-'
      return date.toLocaleDateString(locale, {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      })
    }

    // Started side by side so neither request waits on, or fails with, the other
    onMounted(() => {
      loadOrders()
      loadSubmittedOrders()
    })

    return {
      t,
      loading,
      error,
      orders,
      submittedOrders,
      submittedLoading,
      submittedError,
      formatMoney,
      getOrdersByStatus,
      getOrderStatusClass,
      formatDate,
      loadOrders,
      formatItemCount,
      translateProductName,
      translateCustomerName
    }
  }
}
</script>

<style scoped>
/* Fixed table layout to prevent column shifting */
.orders-table {
  table-layout: fixed;
  width: 100%;
}

/* Column widths */
.col-order-number {
  width: 130px;
}

.col-customer {
  width: 180px;
}

.col-items {
  width: 200px;
}

.col-status {
  width: 130px;
}

.col-date {
  width: 140px;
}

.col-value {
  width: 120px;
}

/* Items details styling */
.items-details {
  position: relative;
}

.items-summary {
  cursor: pointer;
  color: #3b82f6;
  font-weight: 500;
  list-style: none;
  user-select: none;
  display: inline-block;
}

.items-summary::-webkit-details-marker {
  display: none;
}

.items-summary::before {
  content: '▶';
  display: inline-block;
  margin-right: 0.375rem;
  font-size: 0.75rem;
  transition: transform 0.2s;
}

.items-details[open] .items-summary::before {
  transform: rotate(90deg);
}

.items-summary:hover {
  color: #2563eb;
  text-decoration: underline;
}

/* Dropdown container */
.items-dropdown {
  position: absolute;
  top: 100%;
  left: 0;
  margin-top: 0.5rem;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow:
    0 4px 6px -1px rgba(0, 0, 0, 0.1),
    0 2px 4px -1px rgba(0, 0, 0, 0.06);
  padding: 0.75rem;
  z-index: 10;
  min-width: 300px;
  max-width: 400px;
}

.item-entry {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
  padding: 0.5rem;
  border-bottom: 1px solid #f1f5f9;
}

.item-entry:last-child {
  border-bottom: none;
}

.item-name {
  font-size: 0.875rem;
  font-weight: 500;
  color: #0f172a;
}

.item-meta {
  font-size: 0.813rem;
  color: #64748b;
}

.col-lead-time {
  width: 110px;
}

.submitted-table td {
  vertical-align: top;
}

/* This table can be a single row, where a floating dropdown would be clipped by the
   scrolling .table-container. Keeping it in the normal flow makes the row grow instead. */
.submitted-table .items-dropdown {
  position: static;
  min-width: 0;
  max-width: 100%;
}

.empty-state {
  text-align: center;
  color: #64748b;
  font-size: 0.938rem;
  padding: 1.5rem;
}
</style>
