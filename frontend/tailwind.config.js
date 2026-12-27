/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  corePlugins: { preflight: false },
  theme: {
    screens: { md: "701px", lg: "1024px" },
    extend: {
      colors: {
        brand: { DEFAULT: "#f5822a", dark: "#d9640f", soft: "#fff0e4" },
        sea: { DEFAULT: "#3f8fb0", soft: "#eaf4f8" },
        ink: "#27343b",
        mist: "#77868d",
      },
      fontSize: { title: ["14px", "1.8"], body: ["11px", "1.9"], tiny: ["9px", "1.7"] },
    },
  },
};
