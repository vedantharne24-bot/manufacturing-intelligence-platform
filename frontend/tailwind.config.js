const v = (n) => `rgb(var(--${n}) / <alpha-value>)`
export default {
  darkMode: ['selector', '[data-theme="dark"]'],
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: { extend: {
    colors: { bg: v('bg'), panel: v('panel'), raised: v('raised'), line: v('line'), ink: v('ink'), mute: v('mute'), amber: v('amber'), cyan: v('cyan'), ok: v('ok'), bad: v('bad') },
    fontFamily: { head: ['"Space Grotesk"', 'sans-serif'], sans: ['Inter', 'sans-serif'], mono: ['"IBM Plex Mono"', 'monospace'] },
    borderRadius: { DEFAULT: '3px', md: '4px' },
  } },
}
