# React + TypeScript + Vite

This template provides a minimal setup to get React working in Vite with HMR and some Oxlint rules.

Currently, two official plugins are available:

- [@vitejs/plugin-react](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react) uses [Oxc](https://oxc.rs)
- [@vitejs/plugin-react-swc](https://github.com/vitejs/vite-plugin-react/blob/main/packages/plugin-react-swc) uses [SWC](https://swc.rs/)

## React Compiler

The React Compiler is not enabled on this template because of its impact on dev & build performances. To add it, see [this documentation](https://react.dev/learn/react-compiler/installation).

## Expanding the Oxlint configuration

If you are developing a production application, we recommend enabling type-aware lint rules by installing `tsrs` and editing `.oxlintrc.json`:

```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "oxc"],
  "options": {
    "typeAware": true
  },
  "rules": {
    "react/rules-of-hooks": "error",
    "react/only-export-components": ["warn", { "allowConstantExport": true }]
  }
}
```

See the [Oxlint rules documentation](https://oxc.rs/docs/guide/usage/linter/rules) for the full list of rules and categories.

## Cyber Investigation Studio D5

The simulated Studio is available at `/investigation/studio`, with links to and from the original investigation. From `src/frontend`, build with `npm run build` and serve with `npm run preview -- --host 127.0.0.1 --port 41739 --strictPort`. The simulation runs in the browser.

Run unit tests with `node node_modules/vitest/vitest.mjs run`. The standalone browser qualification uses the existing Playwright dependency and the production bundle. Run it with the local preview stopped.

```sh
STUDIO_CHROME=/path/to/local/chrome \
STUDIO_AXE=/path/to/local/axe.min.js \
STUDIO_BASELINE_DIST=/path/to/original/dist \
node scripts/qualify-studio.mjs
```

The Chrome path is optional when Playwright Chromium is installed. The axe and baseline paths enable their respective checks. The command starts its own loopback servers and writes screenshots and raw results under `docs/preuves/reprise-lot-01-d5-20261212/`. Set `STUDIO_EVIDENCE` to an absolute directory to write a separate run. [Design and data](../../docs/design/studio-d5.md) · [Qualification](../../docs/preuves/reprise-lot-01-d5-20261212/README.md)
