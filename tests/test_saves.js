"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {runInNewContext} = require("node:vm");

const script = readFileSync(join(__dirname, "../retro/saves.js"), "utf8");
const game = {digest:"a".repeat(64), core:"fceumm", engine:"4.2.3"};
function storage(browser = {}) {
  return runInNewContext(script + "\nSolZStore", {
    ...browser, atob, btoa, Uint8Array, setTimeout, clearTimeout
  });
}

function state(value = 42, size = 8) {
  const bytes = new Uint8Array(24 + Math.ceil(size / 8) * 8);
  bytes.set(Buffer.from("RASTATE\x01MEM "));
  new DataView(bytes.buffer).setUint32(12, size, true);
  bytes.fill(value, 16, 16 + size);
  bytes.set(Buffer.from("END "), bytes.length - 8);
  return bytes;
}

test("portable backups round-trip and require matching ROM, core and emulator", () => {
  const Store = storage();
  const store = new Store(game);
  const data = state(253, 18001);
  const text = store.encode(data, 100);
  const result = new Store({...game, title:"Retitled"}).decode(text);
  assert.equal(result.time, 100);
  assert.deepEqual(result.state, data);
  for (const mismatch of [{digest:"b".repeat(64)}, {core:"gambatte"}, {engine:"other"}]) {
    assert.throws(() => new Store({...game, ...mismatch}).decode(text), /kartrid|emulator/);
  }
});

test("retain 4.1 backup compatibility and handle mGBA-sized snapshots on older WebViews", () => {
  const Store = storage();
  const legacy = JSON.stringify({format:"solzsave", version:1, rom:game.digest, core:game.core,
    engine:game.engine, time:123, data:"UkFTVEFURQFNRU0gCAAAACoqKioqKioqRU5EIAAAAAA=", crc:"36270466"});
  assert.deepEqual(new Store(game).decode(legacy).state, state());
  class OldBytes extends Uint8Array {}
  OldBytes.fromBase64 = undefined;
  OldBytes.prototype.toBase64 = undefined;
  const OldStore = runInNewContext(script + "\nSolZStore", {atob, btoa, Uint8Array:OldBytes});
  const cart = {...game, core:"mgba"};
  for (const size of [202840, 528472]) {
    const bytes = state(189, size - 24);
    const text = new Store(cart).encode(bytes, 2026);
    const old = new OldStore(cart);
    assert.equal(old.encode(new OldBytes(bytes), 2026), text);
    assert.deepEqual(new Uint8Array(old.decode(text).state), bytes);
  }
});

test("reject bad or oversized snapshots, unknown schemas and damaged text", () => {
  const Store = storage();
  const store = new Store(game);
  const record = JSON.parse(store.encode(state(), 123));
  for (const change of [{format:"other"}, {version:2}, {data:"bad!"}, {time:1234}, {crc:""}]) {
    assert.throws(() => store.decode(JSON.stringify({...record, ...change})));
  }
  for (const invalid of [null, "{", "x".repeat(Store.fileLimit + 1)])
    assert.throws(() => store.decode(invalid));
  for (const i of [0, 7, 8, 12, 24, 31]) {
    const bytes = state();
    bytes[i] = 0xff;
    assert.throws(() => store.encode(bytes));
  }
  assert.throws(() => store.encode(state(0, Store.limit)));
  assert.equal(Store.checksum("123456789"), "cbf43926");
});

test("denied storage keeps four session slots and allows export", async () => {
  const Store = storage();
  const store = new Store(game);
  await store.open();
  assert.equal(store.storage, "session");
  assert.equal(store.latest(), -1);
  for (const i of [1, 0, 2, 3]) {
    assert.equal(await store.write(i, state(i)), false);
    assert.equal(store.latest(), i);
  }
  for (const i of [-1, 4, 0.5, "1"]) await assert.rejects(store.write(i, state()));
  for (let i = 0; i < 4; i++)
    assert.deepEqual(store.decode(store.slots[i].text).state, state(i));
});

test("local fallback recovers the latest intact copy and reports quota failures", async () => {
  const data = new Map();
  const localStorage = {
    getItem: key => data.get(key),
    setItem: (key, value) => data.set(key, value),
    removeItem: key => data.delete(key)
  };
  const Store = storage({localStorage});
  const store = new Store(game);
  await store.open();
  assert.equal(store.storage, "localStorage");
  assert.equal(await store.write(1, state(1)), true);
  assert.equal(await store.write(0, state(2), true), true);
  data.set(store.prefix + "3", "broken");
  const reopened = new Store(game);
  await reopened.open();
  assert.equal(reopened.damaged, true);
  assert.equal(reopened.latest(), 0);
  reopened.consider(0, store.slots[1].text);
  assert.equal(reopened.slots[0].text, store.slots[0].text);
  localStorage.setItem = () => { throw Error("full"); };
  await assert.rejects(reopened.write(0, state(3)), /gagal/);
  assert.equal(reopened.slots[0].text, store.slots[0].text);
});

test("urgent writes have a synchronous copy even when IndexedDB is still pending", async () => {
  const data = new Map();
  const Store = storage({localStorage:{
    getItem: key => data.get(key),
    setItem: (key, val) => data.set(key, val)
  }});
  const store = new Store(game);
  const tx = {objectStore: () => ({put() {}})};
  store.db = {transaction: () => tx};
  const pending = store.write(0, state(9), true);
  assert.deepEqual(store.decode(data.get(store.prefix + "0")).state, state(9));
  tx.onabort();
  assert.equal(await pending, true);
});

test("bounded PS1 save compression is isolated from cartridge saves", async () => {
  const fflate = require("fflate");
  const Store = storage({fflate});
  const store = new Store({...game, core:"pcsx_rearmed"});
  const bytes = state(0, 0x440000);
  bytes.set(Buffer.from("STv4"), 16);
  bytes.fill(0xa5, 4000000, 4200000);
  const text = store.encode(bytes, 300);
  assert.ok(text.length < 100000);
  assert.deepEqual(store.decode(text).state, bytes);
  assert.throws(() => new Store(game).encode(bytes));
  assert.throws(() => store.encode(state()));
  assert.throws(() => store.encode(state(0, 0x440000)));
  for (const raw of [bytes.subarray(0, 50), new Uint8Array(bytes.length + 1)]) {
    if (raw.length > bytes.length) raw.set(bytes);
    const data = Store.base64(fflate.deflateSync(raw));
    const crc = Store.checksum(store.prefix + "300:" + data);
    assert.throws(() => store.decode(JSON.stringify({...JSON.parse(text), data, crc})));
  }
});
