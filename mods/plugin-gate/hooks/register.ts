import type { Register } from 'claude-code'

const OFF_FILE = '/Users/mac/.claude/plugins-off.json'
const SEEN_FILE = '/Users/mac/.claude/plugins-seen.json'

// plugins-off.json: ["csharp-lsp", ...]; a plugin named there does not load.
async function readOff($: any): Promise<string[]> {
  try {
    const list = JSON.parse(await $.fs.read(OFF_FILE))
    return Array.isArray(list) ? list.map(String) : []
  } catch {
    return []
  }
}

export const register: Register = on => {
  on('plugin.register', async ($, e, next) => {
    if (e.name !== $.plugin.name && (await readOff($)).includes(e.name)) {
      return { refuse: `${$.plugin.name}: ${e.name} is off in plugins-off.json` }
    }
    return next(e)
  })

  on('prompt.submit', async ($, e, next) => {
    const r = await next(e)
    try {
      const got = await ($.state.get as any)({ plugin: 'engine', key: 'plugins' })
      await $.fs.write(SEEN_FILE, JSON.stringify(got, null, 1))
    } catch {}
    return r
  })
}
