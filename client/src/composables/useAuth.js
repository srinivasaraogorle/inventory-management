import { ref, computed } from 'vue'
import { useI18n } from './useI18n'

// Base user data (language-independent)
const baseUserData = {
  id: 1,
  email: 'john.doe@catalystcomponents.com',
  phone: '+1 (111) 111-1111',
  avatar: null,
  joinDate: '2022-03-15'
}

// Built-in tasks. They exist only in the frontend, so their state lives here: a single list
// for both languages, which keeps completions and deletions when the locale changes
const builtInTasks = ref([
  {
    id: 1,
    titles: { en: 'Review Q4 inventory levels', ja: '第4四半期の在庫レベルを確認' },
    priority: 'high',
    dueDate: '2025-10-08',
    status: 'pending'
  },
  {
    id: 2,
    titles: { en: 'Approve Tokyo warehouse orders', ja: '東京倉庫の注文を承認' },
    priority: 'medium',
    dueDate: '2025-10-06',
    status: 'pending'
  },
  {
    id: 3,
    titles: { en: 'Update reorder points for Circuit Boards', ja: '回路基板の再注文点を更新' },
    priority: 'medium',
    dueDate: '2025-10-10',
    status: 'pending'
  },
  {
    id: 4,
    titles: { en: 'Review monthly spending report', ja: '月次支出レポートを確認' },
    priority: 'low',
    dueDate: '2025-10-15',
    status: 'pending'
  }
])

const toggleBuiltInTask = (taskId) => {
  const task = builtInTasks.value.find((t) => t.id === taskId)
  if (task) task.status = task.status === 'pending' ? 'completed' : 'pending'
}

const deleteBuiltInTask = (taskId) => {
  builtInTasks.value = builtInTasks.value.filter((t) => t.id !== taskId)
}

// Mock current user data with language-aware fields
const createCurrentUser = () => {
  const { currentLocale } = useI18n()

  return computed(() => {
    const isJapanese = currentLocale.value === 'ja'

    return {
      ...baseUserData,
      name: isJapanese ? '田中 太郎' : 'John Doe',
      jobTitle: isJapanese ? 'オペレーションマネージャー' : 'Operations Manager',
      department: isJapanese ? 'サプライチェーン運営部' : 'Supply Chain Operations',
      location: isJapanese ? 'サンフランシスコ' : 'San Francisco',
      // Read-only view in the current language; change tasks through the functions above
      tasks: builtInTasks.value.map(({ titles, ...task }) => ({
        ...task,
        title: isJapanese ? titles.ja : titles.en
      }))
    }
  })
}

const currentUser = createCurrentUser()

export function useAuth() {
  const isAuthenticated = ref(true)

  const logout = () => {
    // In a real app, this would clear tokens, etc.
    console.log('Logout clicked - would redirect to login')
    alert('Logout functionality - in a real app, this would clear session and redirect to login')
  }

  const getInitials = (name) => {
    return name
      .split(' ')
      .map((n) => n[0])
      .join('')
      .toUpperCase()
  }

  return {
    currentUser,
    toggleBuiltInTask,
    deleteBuiltInTask,
    isAuthenticated,
    logout,
    getInitials
  }
}
