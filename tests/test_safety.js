const fs = require('node:fs')
const vm = require('node:vm')
const assert = require('node:assert/strict')
const path = require('node:path')
const scope = {}
vm.createContext(scope)
vm.runInContext(fs.readFileSync(path.join(__dirname, '../plugin/Safety.js'), 'utf8'), scope)
assert.equal(scope.validSettings(1, 200), true)
for (const m of [NaN, Infinity, 0, -1, 241]) {
    assert.equal(scope.validSettings(m, 200), false)
}
assert.equal(scope.validSettings(1, 200.5), false)
assert.equal(scope.validPosition([0, 2560]), true)
for (const point of [null, {}, [], [1], [1, 2, 3], [NaN, 1], [Infinity, 1], [-1, 0], ['2', 1], [100001, 0]]) {
    assert.equal(scope.validPosition(point), false)
}
assert.equal(scope.sharedText('<img src="https://example.invalid/track">&'), '＜img src="https://example.invalid/track"＞＆')
assert.equal(scope.sharedText('x'.repeat(1000)).length, 400)
const de = JSON.parse(fs.readFileSync(path.join(__dirname, '../plugin/i18n/de.json')))
const en = JSON.parse(fs.readFileSync(path.join(__dirname, '../plugin/i18n/en.json')))
assert.deepEqual(Object.keys(de).sort(), Object.keys(en).sort())
console.log('Settings, shared text sinks and translation keys passed.')
