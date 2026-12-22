import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
export default defineConfig({
  plugins: [
    tailwindcss(),
    react(),
  ],
  resolve: {
    alias: {
      '@': `${import.meta.dirname}/src`,
      '@testing-library/dom': `/tmp/test-libs/node_modules/@testing-library/dom`,
      '@testing-library/jest-dom': `/tmp/test-libs/node_modules/@testing-library/jest-dom`,
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: [`${import.meta.dirname}/src/test/setup.ts`],
    server: {
      deps: {
        inline: ['@testing-library/user-event', '@testing-library/react', '@testing-library/jest-dom'],
      },
    },
  },
})
