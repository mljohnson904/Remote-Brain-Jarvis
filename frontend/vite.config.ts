import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  const { REMOTE_BRAIN_API_ORIGIN } = loadEnv(mode, '.', 'REMOTE_BRAIN_')
  return {
    server: {
      proxy: REMOTE_BRAIN_API_ORIGIN ? { '/api': { target: REMOTE_BRAIN_API_ORIGIN, changeOrigin: false } } : undefined,
    },
  }
})
