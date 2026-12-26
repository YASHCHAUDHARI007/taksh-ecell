// Fails if any page in dist links to a page or file that does not exist, or has an unfilled placeholder.
import assert from 'node:assert/strict'
import { existsSync, readdirSync, readFileSync } from 'node:fs'

const pages = readdirSync('dist').filter((f) => f.endsWith('.html'))
assert.equal(pages.length, 6)
let links = 0
for (const page of pages) {
  const html = readFileSync(`dist/${page}`, 'utf8')
  assert.ok(!/{{|undefined|<!-- (head|header|footer) -->/.test(html), `${page} has an unfilled placeholder`)
  assert.equal(html.match(/<h1/g)?.length, 1, `${page} needs exactly one h1`)
  for (const [, url] of html.matchAll(/(?:href|src|srcset)="(\/[^"#?]*)|url\((\/[^)]+)\)/g).map((m) => [0, m[1] ?? m[2]])) {
    const path = `dist${url === '/' ? '/index' : url}`
    assert.ok(existsSync(path) || existsSync(`${path}.html`), `${page} links to missing ${url}`)
    links++
  }
}
for (const size of ['wide', 'tall']) assert.equal(readdirSync(`dist/flight/${size}`).length, 120, `${size} frames`)
console.log(`${pages.length} pages, ${links} internal links and 240 frames ok`)
