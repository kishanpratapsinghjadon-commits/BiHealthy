/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: { ink: '#14251d', forest: '#176b4d', mint: '#e4f5ed', lime: '#9ee493' },
      boxShadow: { lift: '0 18px 45px rgba(24, 73, 52, .10)' },
    },
  },
  plugins: [],
}
