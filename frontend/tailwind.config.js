/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        base: {
          950: "#070b14",
          900: "#0a0f1c",
          850: "#0d1424",
          800: "#111a2e",
          750: "#152036",
          700: "#1b2a45",
        },
        accent: {
          DEFAULT: "#6366f1",
          soft: "#818cf8",
          cyan: "#22d3ee",
        },
        panel: "#0f172a",
        line: "#1e293b",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        glow: "0 0 24px -6px rgba(99,102,241,0.55)",
        "glow-cyan": "0 0 24px -6px rgba(34,211,238,0.5)",
        panel: "0 4px 24px -8px rgba(0,0,0,0.6)",
      },
      animation: {
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "float-y": "floatY 6s ease-in-out infinite",
        "dash-flow": "dashFlow 1.4s linear infinite",
        shimmer: "shimmer 1.8s linear infinite",
        "spin-slow": "spin 6s linear infinite",
      },
      keyframes: {
        floatY: {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-6px)" },
        },
        dashFlow: {
          to: { strokeDashoffset: -12 },
        },
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
      },
    },
  },
  plugins: [],
};
