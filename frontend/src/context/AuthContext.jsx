import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import * as authApi from '../api/auth.js'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  // user: undefined while checking, null when logged out
  const [user, setUser] = useState(undefined)
  const [error, setError] = useState('')

  const check = useCallback(() => {
    setError('')
    authApi.getMe().then(setUser, (e) => {
      if (e.status === 401) setUser(null)
      else setError(e.message)
    })
  }, [])
  useEffect(check, [check])

  const login = async (username, password) => setUser(await authApi.login(username, password))
  const logout = async () => {
    await authApi.logout()
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, error, check, login, logout }}>{children}</AuthContext.Provider>
}
