const fs = require('node:fs')
const vm = require('node:vm')
const assert = require('node:assert/strict')
const path = require('node:path')
const scope = {}
vm.createContext(scope)
vm.runInContext(fs.readFileSync(path.join(__dirname, '../plugin/Safety.js'), 'utf8'), scope)
const status = { minutes: 1, size: 200, armed: false, state: 'off', message: '' }
assert.equal(scope.validStatus(status), true)
for (const value of [null, [], {}, {...status, armed: 'true'}, {...status, minutes: Infinity},
    {...status, size: -1}, {...status, state: '<img src=x>'}, {...status, message: '<b>ready</b>'}]) {
    assert.equal(scope.validStatus(value), false)
}
const de = JSON.parse(fs.readFileSync(path.join(__dirname, '../plugin/i18n/de.json')))
const en = JSON.parse(fs.readFileSync(path.join(__dirname, '../plugin/i18n/en.json')))
assert.deepEqual(Object.keys(de).sort(), Object.keys(en).sort())
console.log('PASS: status validation and translation keys')
