// Browser and Node. Only extract the numeric counters printed by the game.
function parseSession(text) {
  function check(ok, reason) {
    if (!ok) throw Error(reason)
  }
  const bad = 'Choose an unedited Frontiers SESSION.TXT from graphics build 06 through 06g, 07a through 07e, 08a through 08c, 09a, 11, 12b, 13b or 14a.'
  check(typeof text === 'string' && text.length <= 16384 && !/[^\r\n\x20-\x7e]/.test(text), bad)
  const lines = text.trimEnd().split(/\r?\n/)
  check(lines[0] === 'Frontiers original Xbox' && /^Graphics revision (?:06[a-g]?|07[abcde]|08[abc]|09a|11|12b|13b|14a)$/.test(lines[1]), bad)
  const revision = lines[1].slice('Graphics revision '.length)
  function field(name) {
    const found = lines.filter(line => line.startsWith(name + ' '))
    check(found.length === 1, bad)
    return found[0].slice(name.length).trim()
  }
  function values(name, n) {
    const v = field(name).split(/ +/)
    check(v.length === n && v.every(x => /^\d{1,10}$/.test(x) && Number(x) <= 4294967295), bad)
    return v.map(Number)
  }
  const num = name => values(name, 1)[0]
  const n = num('Intervals'), elapsed = num('Elapsed ms')
  check(n > 0 && n <= 1024 && elapsed > 0, 'Walk in the world before saving a new report.')
  const fps = Math.floor((10000 * n + Math.floor(elapsed / 2)) / elapsed) / 10
  check(field('Gameplay FPS') === fps.toFixed(1), 'Frame count, elapsed time and FPS disagree.')
  const median = num('Median ms'), tail = num('99th percentile ms'), peak = num('Worst ms')
  const stalls = num('Frames >= 100 ms')
  check(median <= tail && tail <= peak && (peak >= 100) === (stalls > 0) && stalls <= n, bad)
  const labels = 'network movement music sky scenery actors effects overlay HUD flip'
  check(field('Order') === labels, bad)
  const names = labels.split(' ')
  const totals = values('Totals', names.length), worst = values('Worst  ', names.length)
  check(totals.every((v,i) => v >= worst[i]), bad)
  const byName = row => Object.fromEntries(names.map((key,i) => [key,row[i]]))
  const r = {revision, intervals:n, elapsed_ms:elapsed, fps, median_ms:median,
    p99_ms:tail, worst_ms:peak, stalls, errors:num('File read failures'),
    low_kib:num('Lowest sampled free KiB'), read_ms:num('Read ms'), wait_ms:num('GPU wait ms'),
    total_ms:byName(totals), slow_ms:byName(worst)}
  if (revision !== '06') {
    for (const [key,label] of [['vblank','Vblank wait'],['reset','Command reset']]) {
      r[key+'_ms'] = num(label+' ms')
      r['slow_'+key+'_ms'] = num('Worst frame '+(key === 'vblank' ? 'vblank' : 'command reset')+' ms')
      check(r[key+'_ms'] >= r['slow_'+key+'_ms'], bad)
    }
  }
  for (const name of ['actor draws','scenery draws','vertices','triangles']) {
    r['slow_'+name.replace(' ','_')] = num('Worst frame '+name)
  }
  return r
}
if (typeof module !== 'undefined' && module.exports) module.exports = parseSession
