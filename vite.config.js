import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import site from './site.config.js'

const pages = ['index', 'story', 'programme', 'club', 'register', '404']
const partial = (name) => readFileSync(new URL(`./partials/${name}.html`, import.meta.url), 'utf8')
const host = process.env.VERCEL_PROJECT_PRODUCTION_URL

const values = {
  when: [site.dates, site.month].filter(Boolean).join(' '),
  email: site.email,
  registerHref: site.registerUrl || `mailto:${site.email}?subject=${encodeURIComponent('Register me for Taksh')}`,
  registerLabel: site.registerUrl ? 'Open the registration form' : 'Email us to register',
  registerNote: site.registerUrl ? '' : 'The online form is not open yet, so registration is by email for now.',
  origin: host ? `https://${host}` : '',
}

// Fills <!-- header --> style partials and {{values}} into every page.
const template = {
  name: 'template',
  transformIndexHtml: {
    order: 'pre',
    handler(html, { path }) {
      const page = path.replace(/^\/|\.html$/g, '') || 'index'
      return html
        .replace(/<!-- (head|header|footer) -->/g, (_, name) => partial(name))
        .replaceAll(`href="/${page}"`, `href="/${page}" aria-current="page"`)
        .replace('{{path}}', page === 'index' ? '/' : `/${page}`)
        .replace(/{{(\w+)}}/g, (_, key) => values[key])
    },
  },
}

export default defineConfig({
  appType: 'mpa',
  plugins: [template],
  build: { rolldownOptions: { input: Object.fromEntries(pages.map((p) => [p, `${p}.html`])) } },
})
