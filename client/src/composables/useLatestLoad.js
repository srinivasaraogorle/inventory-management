import { ref } from 'vue'

// Loading and error state for a view's data. Filter changes can start a new load before the
// previous one finishes, and responses can arrive in any order, so only the newest request
// is allowed to update the data, the error and the loading flag.
export function useLatestLoad(fetchData, applyData) {
  const loading = ref(true)
  // Holds the thrown error; views show their own translated message
  const error = ref(null)
  let latestRequestId = 0

  const load = async () => {
    const requestId = ++latestRequestId
    loading.value = true
    error.value = null
    try {
      const data = await fetchData()
      if (requestId !== latestRequestId) return
      applyData(data)
    } catch (err) {
      if (requestId !== latestRequestId) return
      console.error('Failed to load data:', err)
      error.value = err
    } finally {
      // A superseded request must not end the loading state of the newer one
      if (requestId === latestRequestId) loading.value = false
    }
  }

  return { loading, error, load }
}
