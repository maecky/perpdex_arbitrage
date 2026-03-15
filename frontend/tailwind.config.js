/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink: '#101826',
        mist: '#eef4ff',
        sky: '#7cc7ff',
        ocean: '#0d3a5c',
        positive: '#1f9d68',
        negative: '#c34a36',
      },
      fontFamily: {
        display: ['"Space Grotesk"', 'sans-serif'],
        body: ['"Plus Jakarta Sans"', 'sans-serif'],
      },
      boxShadow: {
        panel: '0 24px 80px rgba(14, 28, 48, 0.16)',
      },
      backgroundImage: {
        grain:
          'radial-gradient(circle at 20% 20%, rgba(124, 199, 255, 0.22), transparent 30%), radial-gradient(circle at 80% 0%, rgba(17, 110, 132, 0.22), transparent 26%), linear-gradient(180deg, #f8fbff 0%, #edf4fb 55%, #e7eff8 100%)',
      },
    },
  },
  plugins: [],
}
