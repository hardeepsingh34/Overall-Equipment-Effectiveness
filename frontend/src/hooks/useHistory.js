import { useCallback, useReducer } from 'react'

const LIMIT = 100

function reducer(state, action) {
  const { past, present, future, group } = state
  switch (action.type) {
    case 'reset': return { past: [], present: action.value, future: [], group: null }
    case 'set': {
      const next = typeof action.value === 'function' ? action.value(present) : action.value
      if (next === present) return state
      // Steps of one gesture, such as dragging in a colour picker, are undone together.
      if (action.group && action.group === group) return { past, present: next, future: [], group }
      return { past: [...past, present].slice(-LIMIT), present: next, future: [], group: action.group ?? null }
    }
    case 'undo': return past.length
      ? { past: past.slice(0, -1), present: past[past.length - 1], future: [present, ...future], group: null } : state
    case 'redo': return future.length
      ? { past: [...past, present], present: future[0], future: future.slice(1), group: null } : state
    default: return state
  }
}

/** A value with undo and redo. */
export function useHistory() {
  const [state, dispatch] = useReducer(reducer, { past: [], present: null, future: [], group: null })
  return {
    value: state.present,
    set: useCallback((value, group) => dispatch({ type: 'set', value, group }), []),
    reset: useCallback((value) => dispatch({ type: 'reset', value }), []),
    undo: useCallback(() => dispatch({ type: 'undo' }), []),
    redo: useCallback(() => dispatch({ type: 'redo' }), []),
    canUndo: state.past.length > 0,
    canRedo: state.future.length > 0,
  }
}
