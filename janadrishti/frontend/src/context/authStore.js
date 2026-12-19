import { createContext } from 'react';

export const AuthContext = createContext({
  user: null,
  token: null,
  loading: true,
  login: async () => null,
  logout: () => {},
  refreshProfile: async () => null,
});
