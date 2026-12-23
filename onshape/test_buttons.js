// Browser-independent event tests. No real keys or user documents are touched.
const assert = require("node:assert/strict");
let connection, editing = false, focused = true;
const events = [];
global.location = {origin:"https://cad.onshape.com", pathname:"/documents/test"};
global.document = {
  hasFocus: () => focused,
  addEventListener() {},
  activeElement: {closest:() => editing, dispatchEvent: e => events.push(e)}
};
global.window = {addEventListener() {}};
global.KeyboardEvent = class {
  constructor(type, options) { this.type = type; Object.assign(this, options); }
};
global.WebSocket = class {
  constructor(url, protocol) {
    assert.equal(url,"wss://127.51.68.120:8181/buttons");
    assert.equal(protocol,"spacemouse.keys");
    connection = this;
  }
};
require("./brave/buttons.js");
async function test() {
  const send = steps => connection.onmessage({data: JSON.stringify({steps,mods:[]})});
  await send(["Ctrl+Z","Shift+slash"]);
  assert.deepEqual(events.map(e => e.type),["keydown","keyup","keydown","keyup"]);
  assert.equal(events[0].ctrlKey,true);
  assert.equal(events[0].keyCode,90);
  assert.equal(events[2].key,"?");
  editing = true;
  await send(["Delete"]);
  editing = false;
  focused = false;
  await send(["Ctrl+Y"]);
  assert.equal(events.length,4);
  console.log("Shortcut simulation passed");
}
test().catch(e => {console.error(e); process.exitCode = 1;});
