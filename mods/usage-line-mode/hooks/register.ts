// usage-line (daboy-dev/claude-code-usage-line, MIT) with one addition:
// "Mode <kind>" in front, read from ~/.claude/mode (written by toolkit switch.py).

import type { EngineInterface, On, PluginOptions } from 'claude-code'

import { isTimeDependent, optionsOf, runsFor } from './format'
import type { Run, Usage } from './format'

const TICK_MS = 60_000
const BAND_MARGIN = 4

let latest: Usage | undefined
let drawn = false
let answered = false
let mode = ''

async function refreshMode($: EngineInterface): Promise<boolean> {
  let next = ''
  try {
    const home = await $.env.get('HOME')
    next = String(await $.fs.read(`${home}/.claude/mode`)).split('\n').map((x) => x.trim()).filter(Boolean).join(' · ')
  } catch {
    next = ''
  }
  const changed = next !== mode
  mode = next
  return changed
}

async function refresh($: EngineInterface): Promise<void> {
  try {
    latest = await $.session.usage()
  } catch {
    // Keep whatever we had; the next session.measure brings fresh figures.
  }
}

export function register(on: On, options: PluginOptions): void {
  const opts = optionsOf(options)

  on('session.start', async ($, e, next) => {
    await refresh($)
    await refreshMode($)
    $.clock.every(TICK_MS, async () => {
      const changed = await refreshMode($)
      if (drawn && (changed || isTimeDependent(latest))) $.ui.invalidate('ui.render')
    })
    return next(e)
  })

  on('classic.SessionStart', { source: ['clear', 'resume', 'fork'] }, async ($, e, next) => {
    await refresh($)
    await refreshMode($)
    if (drawn) $.ui.invalidate('ui.render')
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    const changed = await refreshMode($)
    if (!answered) {
      answered = true
      if (drawn) $.ui.invalidate('ui.render')
    } else if (changed && drawn) {
      $.ui.invalidate('ui.render')
    }
    return next(e)
  })

  on('session.measure', async ($, e, next) => {
    latest = { rateLimits: e.rateLimits, cost: e.cost }
    if (drawn) $.ui.invalidate('ui.render')
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    drawn = true

    const columns = e.props.bodyColumns > BAND_MARGIN ? e.props.bodyColumns - BAND_MARGIN : undefined
    const shown = answered || !latest ? latest : { rateLimits: latest.rateLimits }
    const usageRuns = runsFor(shown, await $.clock.now(), columns, opts)
    const modeRuns: Run[] = mode
      ? [
          { text: 'Mode ', tone: 'dim' },
          { text: mode, tone: 'plain' },
          ...(usageRuns.length > 0 ? [{ text: '     ', tone: 'dim' } as Run] : []),
        ]
      : []
    const runs = [...modeRuns, ...usageRuns]
    if (runs.length === 0) return next(e)

    const { Box, Text } = $.ui.resolve(e)
    const styled = (r: Run) =>
      r.tone === 'crit'
        ? Text({ color: 'error', children: [r.text] })
        : r.tone === 'warn'
          ? Text({ color: 'warning', children: [r.text] })
          : r.tone === 'dim'
            ? Text({ dimColor: true, children: [r.text] })
            : Text({ children: [r.text] })
    const line = Box({
      flexDirection: 'row',
      children: [Text({ wrap: 'truncate-end', children: runs.map(styled) })],
    })

    const others = await next(e)
    return Box({ flexDirection: 'column', children: [others, line] })
  })
}
