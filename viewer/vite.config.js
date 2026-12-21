import { readFileSync } from 'node:fs'
import { gzipSync } from 'node:zlib'
import { defineConfig } from 'vite'

// Ship a single offline bundle. The HTML and CSS are served directly.
export default defineConfig({
  build: {
    lib: { entry: 'src/main.ts', formats: ['es'], fileName: () => 'viewer.js' },
    chunkSizeWarningLimit: 900,
  },
  plugins: [{
    name: 'agentart-distribution',
    generateBundle(_, bundle) {
      const entry = bundle['viewer.js']
      if (Object.keys(bundle).length !== 1 || entry?.type !== 'chunk') {
        throw new Error('The viewer must be self-contained')
      }
      const license = readFileSync('node_modules/three/LICENSE', 'utf8').replaceAll('\r\n', '\n')
      const source = gzipSync('/*\n' + license + '*/\n' + entry.code, { level: 9 })
      delete bundle['viewer.js']
      this.emitFile({ type: 'asset', fileName: 'viewer.js.gz', source })
    },
  }],
})
