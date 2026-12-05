import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({ root: import.meta.dirname, base: './', plugins: [react()], build: { emptyOutDir: true, rollupOptions: { input: `${import.meta.dirname}/restored-key.html` } } });
