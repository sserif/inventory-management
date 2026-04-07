<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card budget-card">
      <div class="card-header">
        <h3 class="card-title">{{ t('restocking.budgetLabel') }}</h3>
        <span class="budget-value">{{ formatCurrency(budget, currentCurrency) }}</span>
      </div>
      <div class="card-body">
        <input
          type="range"
          min="1000"
          max="100000"
          step="1000"
          v-model.number="budget"
          class="budget-slider"
        />
        <div class="budget-range-labels">
          <span>{{ formatCurrency(1000, currentCurrency) }}</span>
          <span>{{ formatCurrency(100000, currentCurrency) }}</span>
        </div>
      </div>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.itemsToRestock') }}</div>
          <div class="stat-value">{{ summary.total_items }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.totalCost') }}</div>
          <div class="stat-value">{{ formatCurrency(summary.total_cost, currentCurrency) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.budgetRemaining') }}</div>
          <div class="stat-value">{{ formatCurrency(summary.budget_remaining, currentCurrency) }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.itemsToRestock') }} ({{ recommendations.length }})</h3>
        </div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.demandGap') }}</th>
                <th>{{ t('restocking.table.restockQty') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.totalCost') }}</th>
                <th>{{ t('restocking.table.category') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="recommendations.length === 0">
                <td colspan="8" class="empty-state">{{ t('restocking.noRecommendations') }}</td>
              </tr>
              <tr v-for="rec in recommendations" :key="rec.item_sku">
                <td><strong>{{ rec.item_sku }}</strong></td>
                <td>{{ rec.item_name }}</td>
                <td>{{ rec.demand_gap.toLocaleString() }}</td>
                <td>{{ rec.restock_quantity.toLocaleString() }}</td>
                <td>{{ formatCurrency(rec.unit_cost, currentCurrency) }}</td>
                <td><strong>{{ formatCurrency(rec.total_cost, currentCurrency) }}</strong></td>
                <td>{{ rec.category }}</td>
                <td>{{ rec.lead_time_days }} {{ t('restocking.days') }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="order-action">
        <button
          class="btn-primary"
          :disabled="recommendations.length === 0 || submitting || !!orderResult"
          @click="placeOrder"
        >
          {{ submitting ? t('common.loading') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="orderResult" class="card success-banner">
        <div class="success-content">
          <div class="success-title">{{ t('restocking.orderPlaced') }}</div>
          <div class="success-detail">
            <span class="success-label">{{ t('restocking.orderNumber') }}:</span>
            <span class="success-order-number">{{ orderResult.order_number }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency } = useI18n()

    const budget = ref(50000)
    const recommendations = ref([])
    const summary = ref({ total_items: 0, total_cost: 0, budget_remaining: 0 })
    const loading = ref(false)
    const error = ref(null)
    const submitting = ref(false)
    const orderResult = ref(null)

    // Debounce timer reference
    let debounceTimer = null

    const loadRecommendations = async () => {
      loading.value = true
      error.value = null
      // Reset order result when budget changes and new recommendations are loaded
      orderResult.value = null
      try {
        const data = await api.getRestockingRecommendations(budget.value)
        recommendations.value = data.recommendations
        summary.value = data.summary
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
        console.error('Restocking load error:', err)
      } finally {
        loading.value = false
      }
    }

    // Debounced watch on budget (300ms) to avoid flooding the API on slider drag
    watch(budget, () => {
      clearTimeout(debounceTimer)
      debounceTimer = setTimeout(() => {
        loadRecommendations()
      }, 300)
    })

    const placeOrder = async () => {
      if (recommendations.value.length === 0 || submitting.value || orderResult.value) return
      submitting.value = true
      try {
        const result = await api.submitRestockingOrder({
          items: recommendations.value,
          total_cost: summary.value.total_cost
        })
        orderResult.value = result
      } catch (err) {
        error.value = 'Failed to submit restocking order: ' + err.message
        console.error('Restocking order error:', err)
      } finally {
        submitting.value = false
      }
    }

    onMounted(() => loadRecommendations())

    return {
      t,
      currentCurrency,
      formatCurrency,
      budget,
      recommendations,
      summary,
      loading,
      error,
      submitting,
      orderResult,
      loadRecommendations,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card .card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.card-body {
  padding: 1rem 1.5rem 1.5rem;
}

.budget-slider {
  width: 100%;
  margin-top: 0.5rem;
  accent-color: #3b82f6;
  cursor: pointer;
}

.budget-range-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 0.375rem;
  font-size: 0.813rem;
  color: #64748b;
}

.empty-state {
  text-align: center;
  color: #64748b;
  padding: 2rem;
}

.order-action {
  margin-top: 1.5rem;
  display: flex;
  justify-content: flex-end;
}

.btn-primary {
  background: #3b82f6;
  color: white;
  padding: 0.75rem 1.5rem;
  border: none;
  border-radius: 8px;
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}

.btn-primary:hover:not(:disabled) {
  background: #2563eb;
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.success-banner {
  margin-top: 1.5rem;
  border-left: 4px solid #22c55e;
  background: #f0fdf4;
}

.success-content {
  padding: 1rem 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.success-title {
  font-size: 1rem;
  font-weight: 600;
  color: #15803d;
}

.success-detail {
  display: flex;
  gap: 0.5rem;
  font-size: 0.875rem;
  color: #166534;
}

.success-label {
  font-weight: 500;
}

.success-order-number {
  font-weight: 700;
}
</style>
