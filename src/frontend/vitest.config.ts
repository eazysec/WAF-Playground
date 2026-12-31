import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// @testing-library/dom est installé dans /tmp/test-libs (offline bundle).
// Il n'est pas dans node_modules/ car les permissions sont root.
// NODE_PATH permet à Node de le résoudre nativement (require CJS dans @testing-library/react).
process.env.NODE_PATH = [
  process.env.NODE_PATH,
  '/tmp/test-libs/node_modules',
].filter(Boolean).join(':')
export default defineConfig({
  plugins: [
    tailwindcss(),
    react(),
  ],
  resolve: {
    alias: {
      '@': `${import.meta.dirname}/src`,
      '@testing-library/dom': `/tmp/test-libs/node_modules/@testing-library/dom`,
      '@testing-library/jest-dom': `${import.meta.dirname}/src/test/jest-dom-stub.js`,
      'echarts-for-react': `${import.meta.dirname}/src/test/echarts-stub.tsx`,
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: [`${import.meta.dirname}/src/test/setup.ts`],
    server: {
      deps: {
        inline: ['@testing-library/dom', '@testing-library/user-event', '@testing-library/react', '@testing-library/jest-dom'],
      },
    },
  },
})
