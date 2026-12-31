// Stub jest-dom — fournit les matchers nécessaires en environnement offline.
// Versionné dans le repo ; remplace /tmp/test-libs/.../jest-dom (éphémère, incomplet).
// Référencé par vitest.config.ts via l'alias @testing-library/jest-dom.
if (typeof expect !== 'undefined' && typeof expect.extend === 'function') {
  expect.extend({
    toBeInTheDocument(received) {
      const pass = received != null && document.body.contains(received)
      return { pass, message: () => pass ? 'expected not in document' : 'expected in document' }
    },
    toHaveTextContent(received, expected) {
      const text = received?.textContent ?? ''
      const pass = typeof expected === 'string' ? text.includes(expected) : expected.test(text)
      return { pass, message: () => `toHaveTextContent failed` }
    },
    toBeVisible(received) {
      const pass = received != null && received.offsetParent !== null
      return { pass, message: () => 'toBeVisible failed' }
    },
    toBeDisabled(received) {
      const pass = received?.disabled === true
      return { pass, message: () => 'toBeDisabled failed' }
    },
    toHaveAttribute(received, attr, value) {
      if (received == null) {
        return { pass: false, message: () => `toHaveAttribute: element is null` }
      }
      const hasAttr = received.hasAttribute(attr)
      if (value === undefined) {
        return { pass: hasAttr, message: () => `toHaveAttribute: expected element to have attribute "${attr}"` }
      }
      const actual = received.getAttribute(attr)
      const pass = hasAttr && actual === value
      return {
        pass,
        message: () => `toHaveAttribute: expected "${attr}" to be "${value}", got "${actual}"`,
      }
    },
  })
}
