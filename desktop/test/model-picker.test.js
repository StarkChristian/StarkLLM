// The model picker (StarkLLM 2.7): hardware detection, the hardware tiers and the first start on a new PC, with fake
// hardware profiles (no graphics card, integrated graphics, 8/12/16/24 GB cards from NVIDIA and AMD).
const test = require('node:test');
const assert = require('node:assert');
const path = require('path');
const hardware = require('../hardware');
const tiers = require('../model-tiers');
const { languagesFile, loadLanguages } = require('../model-languages');
const { chooseModels } = require('../models');
const { createSpeedMeter, durationParts } = require('../progress');

const GIB = 1024 ** 3;
const TIERS = tiers.loadTiers(tiers.tiersFile(path.join(__dirname, '..', '..')));

const profile = (ramGb, gpus = []) => ({ ram_total: ramGb * GIB, ram_free: ramGb * GIB / 2, cpu: { name: 'cpu', cores: 8 }, gpus, disk_free: 500e9 });
const card = (gb, vendor = 'NVIDIA') => ({ name: `${vendor} card`, vendor, kind: 'discrete', vram_total: gb * GIB, vram_free: null });
const igpu = (gb) => ({ name: 'AMD Radeon 780M Graphics', vendor: 'AMD', kind: 'integrated', vram_total: gb * GIB, vram_free: null });

// ------------------------------------------------------------------ tiers

test('the tiers come from the one data file of the engine', () => {
  assert.ok(TIERS, 'backend/app/core/model_tiers.json was not found');
  assert.deepStrictEqual(TIERS.map((t) => t.id), ['cpu', 'gpu_8', 'gpu_12', 'gpu_24', 'unified', 'unified_24', 'unified_32']);
  assert.ok(TIERS.every((t) => t.text && t.vision), 'every tier names a chat model and an image model');
});

test('one recommended model per hardware tier', () => {
  const tier = (hw) => tiers.chooseTier(hw, TIERS).id;
  assert.strictEqual(tier(profile(8)), 'cpu');
  assert.strictEqual(tier(profile(16)), 'cpu');
  assert.strictEqual(tier(profile(24, [igpu(9.6)])), 'cpu'); // integrated graphics share the memory
  assert.strictEqual(tier(profile(16, [card(8)])), 'gpu_8');
  assert.strictEqual(tier(profile(32, [card(12)])), 'gpu_12');
  assert.strictEqual(tier(profile(32, [card(16, 'AMD')])), 'gpu_12');
  assert.strictEqual(tier(profile(64, [card(24)])), 'gpu_24');
  assert.strictEqual(tier(profile(64, [igpu(2), card(4), card(24)])), 'gpu_24'); // the largest card counts
  assert.strictEqual(tier(profile(16, [card(4)])), 'cpu'); // too small a card: the processor tier
});

test('the desktop app and the engine pick the same sizes as the plan', () => {
  const params = (name) => parseFloat(name.split(':')[1]);
  assert.ok(params(tiers.chooseTier(profile(16), TIERS).text) <= 4);
  assert.ok(params(tiers.chooseTier(profile(16, [card(8)]), TIERS).text) <= 4);
  const mid = params(tiers.chooseTier(profile(32, [card(12)]), TIERS).text);
  assert.ok(mid >= 7 && mid <= 9);
  const big = params(tiers.chooseTier(profile(64, [card(24)]), TIERS).text);
  assert.ok(big >= 14 && big <= 27);
});

test('a missing or broken tier file keeps the older defaults', () => {
  assert.strictEqual(tiers.loadTiers(path.join(__dirname, 'no-such-file.json')), null);
  assert.strictEqual(tiers.chooseTier(profile(16), null), null);
  const c = chooseModels({ installed: [], hw: { ramBytes: 16 * GIB }, recommended: null });
  assert.strictEqual(c.text, 'qwen2.5:7b');
  assert.strictEqual(c.recommendedText, false);
});

// ------------------------------------------------------------------ Macs with Apple Silicon

const fakeMac = (ramGb, model, arch = 'arm64') => hardware.detectHardware({
  run: async (cmd) => { throw new Error(`no program is run on a Mac: ${cmd}`); },
  platform: 'darwin', arch, env: {}, statfs: () => ({ bavail: 100, bsize: 4096 }),
  osmod: { totalmem: () => ramGb * GIB, freemem: () => 0.1 * GIB, cpus: () => Array(8).fill({ model }), homedir: () => '/Users/a' },
});

test('a Mac with Apple Silicon has one memory: the graphics are a part of it, never more memory', async () => {
  const m16 = await fakeMac(16, 'Apple M2');
  assert.deepStrictEqual(m16.gpus, [{ name: 'Apple M2', vendor: 'Apple', kind: 'unified', vram_total: Math.round(16 * GIB * 2 / 3), vram_free: null }]);
  assert.strictEqual(m16.ram_free, null);
  assert.deepStrictEqual(hardware.forModelChoice(m16), { ramBytes: 16 * GIB, vramBytes: Math.round(16 * GIB * 2 / 3) });
  const m8 = await fakeMac(8, 'Apple M1');
  assert.strictEqual(hardware.forModelChoice(m8).vramBytes, 4 * GIB, 'what is left for models is less than what Metal allows');
  const m64 = await fakeMac(64, 'Apple M3 Max');
  assert.strictEqual(hardware.forModelChoice(m64).vramBytes, 48 * GIB);
  assert.strictEqual(tiers.graphicsCard(m64), null, 'not a card of its own');
});

test('Intel Macs and virtual Macs count as processor only', async () => {
  for (const m of [await fakeMac(32, 'Intel(R) Core(TM) i7', 'x64'), await fakeMac(7, 'Apple M1 (Virtual)')]) {
    assert.deepStrictEqual(m.gpus, []);
    assert.strictEqual(tiers.chooseTier(m, TIERS).id, 'cpu');
  }
});

test('the tiers of Macs go by memory and the models fit into the one pool', async () => {
  const tier = async (gb) => tiers.chooseTier(await fakeMac(gb, 'Apple M2'), TIERS);
  for (const [gb, id] of [[8, 'unified'], [16, 'unified'], [24, 'unified_24'], [32, 'unified_32'], [128, 'unified_32']]) assert.strictEqual((await tier(gb)).id, id);
  // without Mac tiers in the file the processor tier applies, never a graphics card tier
  assert.strictEqual(tiers.chooseTier(await fakeMac(64, 'Apple M2'), TIERS.filter((t) => t.kind !== 'unified')).id, 'cpu');
  // sizes on disk in GB (llm_service.py RECOMMENDED_MODELS)
  const size = { 'qwen3:4b-instruct': 2.5, 'qwen3:8b': 5.2, 'qwen3:14b': 9.3 };
  for (const gb of [8, 16, 24, 32, 64]) {
    const m = await fakeMac(gb, 'Apple M2');
    assert.ok(size[(await tier(gb)).text] * 1e9 * 1.25 <= hardware.forModelChoice(m).vramBytes, `${gb} GB`);
  }
});

test('a new Mac below 20 GB gets the small models, from 20 GB qwen3:8b, from 30 GB qwen3:14b', async () => {
  const languages = loadLanguages(languagesFile(path.join(__dirname, '..', '..')));
  const first = async (gb, language, installed = []) => {
    const hw = await fakeMac(gb, 'Apple M4');
    const recommended = tiers.forLanguage(tiers.chooseTier(hw, TIERS), language, languages);
    return chooseModels({ installed, hw: hardware.forModelChoice(hw), recommended, language, languages });
  };
  const small = { de: 'qwen3:4b-instruct', fa: 'gemma3:4b' };
  for (const [gb, text, vision] of [[16, small, 'gemma3:4b'], [18, small, 'gemma3:4b'], [19.9, small, 'gemma3:4b'],
    [20, 'qwen3:8b', 'qwen2.5vl:7b'], [24, 'qwen3:8b', 'qwen2.5vl:7b'], [29.9, 'qwen3:8b', 'qwen2.5vl:7b'],
    [30, 'qwen3:14b', 'gemma3:12b'], [36, 'qwen3:14b', 'gemma3:12b']]) {
    for (const language of ['de', 'fa']) {
      const c = await first(gb, language);
      assert.deepStrictEqual([c.text, c.vision], [text[language] || text, vision], `${gb} GB ${language}`);
    }
  }
  // the same as a PC with 16 GB and no graphics card of its own
  const pc = tiers.chooseTier(profile(16), TIERS);
  const mac = tiers.chooseTier(await fakeMac(16, 'Apple M4'), TIERS);
  assert.deepStrictEqual({ ...mac, id: '', kind: '' }, { ...pc, id: '', kind: '' });
  // a fitting model of 3B or more that is already there is taken first, a smaller one is not
  const model = (name, size, parameterSize) => ({ name, size, family: name.split(':')[0], parameterSize, capabilities: ['completion', 'tools'] });
  for (const gb of [16, 18]) {
    const c = await first(gb, 'de', [model('qwen3:8b', 5.2e9, '8.2B')]);
    assert.strictEqual(c.text, 'qwen3:8b', `${gb} GB`);
    assert.ok(!c.pull.includes('qwen3:8b') && !c.pull.includes('qwen3:4b-instruct'), `${gb} GB`);
    assert.strictEqual((await first(gb, 'de', [model('qwen2.5:1.5b', 986e6, '1.5B')])).text, 'qwen3:4b-instruct', `${gb} GB`);
  }
});

// ------------------------------------------------------------------ first start

test('on a new PC the recommended model of its tier is preselected and downloaded', () => {
  const hw = profile(32, [card(12)]);
  const tier = tiers.chooseTier(hw, TIERS);
  const c = chooseModels({ installed: [], hw: hardware.forModelChoice(hw), recommended: tier });
  assert.strictEqual(c.text, 'qwen3:8b');
  assert.strictEqual(c.vision, 'qwen2.5vl:7b'); // downloaded with the first image, not now
  assert.deepStrictEqual(c.pull, ['nomic-embed-text', 'qwen3:8b']);
  assert.strictEqual(c.recommendedText, true);
});

test('a PC without a graphics card gets a small model', () => {
  const hw = profile(16);
  const c = chooseModels({ installed: [], hw: hardware.forModelChoice(hw), recommended: tiers.chooseTier(hw, TIERS) });
  assert.strictEqual(c.text, 'qwen3:4b-instruct');
  assert.strictEqual(c.vision, 'gemma3:4b');
});

test('a suitable installed model still wins over the recommendation', () => {
  const installed = [{ name: 'qwen3:14b', size: 9.3e9, family: 'qwen3', parameterSize: '14.8B', capabilities: ['completion'] }];
  const hw = profile(64, [card(24)]);
  const c = chooseModels({ installed, hw: hardware.forModelChoice(hw), recommended: tiers.chooseTier(hw, TIERS) });
  assert.strictEqual(c.text, 'qwen3:14b');
  assert.strictEqual(c.recommendedText, false);
});

// ------------------------------------------------------------------ hardware detection

const REG_DESC = [
  'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0000',
  '    DriverDesc    REG_SZ    AMD Radeon RX 7800 XT',
  '',
  'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0001',
  '    DriverDesc    REG_SZ    AMD Radeon(TM) Graphics',
  '',
  'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0002',
  '    DriverDesc    REG_SZ    Microsoft Basic Display Adapter',
  '',
  'End of search: 3 match(es) found.',
];
const REG_QW = [
  'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0000',
  '    HardwareInformation.qwMemorySize    REG_QWORD    0x400000000',
  'End of search: 1 match(es) found.',
];
const REG_DW = [
  'HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0001',
  '    HardwareInformation.MemorySize    REG_BINARY    00000020',
  'End of search: 1 match(es) found.',
];

test('AMD and Intel cards are read from the display adapters in the registry', () => {
  const gpus = hardware.parseDisplayAdapters({ desc: REG_DESC, qw: REG_QW, dw: REG_DW });
  assert.deepStrictEqual(gpus.map((g) => [g.name, g.vendor, g.kind, g.vram_total]), [
    ['AMD Radeon RX 7800 XT', 'AMD', 'discrete', 16 * GIB],
    ['AMD Radeon(TM) Graphics', 'AMD', 'integrated', 512 * 1024 * 1024],
  ]);
});

test('integrated graphics are told apart from cards by name and memory', () => {
  assert.ok(hardware.isIntegrated('Intel(R) Iris(R) Xe Graphics', 128 * 1024 * 1024));
  assert.ok(hardware.isIntegrated('Intel(R) Arc(TM) 140V GPU', 0));
  assert.ok(!hardware.isIntegrated('Intel(R) Arc(TM) A770 Graphics', 16 * GIB));
  assert.ok(hardware.isIntegrated('AMD Radeon 890M Graphics', 512 * 1024 * 1024));
  assert.ok(!hardware.isIntegrated('NVIDIA GeForce RTX 4060 Laptop GPU', 8 * GIB));
});

const fakeOs = (ramGb) => ({ totalmem: () => ramGb * GIB, freemem: () => ramGb * GIB / 2, cpus: () => Array(16).fill({ model: 'AMD Ryzen 7 7840HS ' }), homedir: () => 'C:\\Users\\x' });
const statfs = () => ({ bavail: 100, bsize: 1e9 });

test('an NVIDIA PC: nvidia-smi gives the card, the registry copy of it is not counted twice', async () => {
  const run = async (cmd, args) => {
    if (cmd === 'C:\\Windows\\System32\\nvidia-smi.exe') return { code: 0, lines: ['NVIDIA GeForce RTX 4070, 12282, 11000'] };
    const v = args[args.length - 1];
    if (v === 'DriverDesc') return { code: 0, lines: ['HKEY_LOCAL_MACHINE\\X\\0000', '    DriverDesc    REG_SZ    NVIDIA GeForce RTX 4070', 'HKEY_LOCAL_MACHINE\\X\\0001', '    DriverDesc    REG_SZ    Intel(R) UHD Graphics 770'] };
    return { code: 1, lines: [] };
  };
  const hw = await hardware.detectHardware({ run, platform: 'win32', osmod: fakeOs(32), statfs, env: { Path: '.;C:\\Windows\\System32' }, exists: (f) => f.endsWith('nvidia-smi.exe'), now: () => new Date('2026-11-28T10:00:00Z') });
  assert.deepStrictEqual(hw.gpus.map((g) => [g.name, g.kind]), [['NVIDIA GeForce RTX 4070', 'discrete'], ['Intel(R) UHD Graphics 770', 'integrated']]);
  assert.strictEqual(hw.gpus[0].vram_total, 12282 * 1024 * 1024);
  assert.strictEqual(hw.gpus[1].vram_total, 0); // Ollama does not use it
  assert.strictEqual(hw.cpu.name, 'AMD Ryzen 7 7840HS');
  assert.strictEqual(hw.cpu.cores, 16);
  assert.strictEqual(hw.disk_free, 100e9);
  assert.strictEqual(hardware.forModelChoice(hw).vramBytes, 12282 * 1024 * 1024);
  assert.strictEqual(tiers.chooseTier(hw, TIERS).id, 'gpu_12');
});

test('integrated graphics Ollama uses count with their share of the memory', async () => {
  const run = async (cmd, args) => (cmd === 'C:\\Windows\\System32\\reg.exe' && args[args.length - 1] === 'DriverDesc'
    ? { code: 0, lines: ['HKEY_LOCAL_MACHINE\\X\\0000', '    DriverDesc    REG_SZ    AMD Radeon 780M Graphics'] }
    : { code: 1, lines: [] });
  const hw = await hardware.detectHardware({ run, platform: 'win32', osmod: fakeOs(24), statfs, env: {}, integrated: { name: 'AMD Radeon 780M Graphics', totalBytes: 19.9 * GIB } });
  assert.strictEqual(hw.gpus.length, 1);
  assert.strictEqual(hw.gpus[0].kind, 'integrated');
  assert.strictEqual(hw.gpus[0].vram_total, Math.floor(24 * GIB * 0.4));
  assert.strictEqual(tiers.chooseTier(hw, TIERS).id, 'cpu');
});

test('without nvidia-smi and outside Windows only memory, processor and disk are known', async () => {
  const run = async () => ({ code: -1, lines: [], enoent: true });
  const hw = await hardware.detectHardware({ run, platform: 'linux', osmod: fakeOs(8), statfs: () => { throw new Error('no'); }, env: {} });
  assert.deepStrictEqual(hw.gpus, []);
  assert.strictEqual(hw.ram_total, 8 * GIB);
  assert.strictEqual(hw.disk_free, null);
});

test('the disk space is measured where Ollama will keep the models, also before that folder exists', () => {
  const seen = [];
  const free = hardware.modelsDiskFree({ env: { OLLAMA_MODELS: path.join('D:', 'models', 'ollama') }, home: 'C:', statfs: (dir) => {
    seen.push(dir);
    if (dir !== path.join('D:', 'models')) throw new Error('ENOENT');
    return { bavail: 2, bsize: 4096 };
  } });
  assert.strictEqual(free, 8192);
  assert.strictEqual(seen[0], path.join('D:', 'models', 'ollama'));
});

// ------------------------------------------------------------------ download time

test('the time left is measured from the download itself, only after its first seconds', () => {
  const s = createSpeedMeter();
  s.feed(0, 5e9, 0);
  s.feed(50e6, 5e9, 1000);
  assert.strictEqual(s.bytesPerSecond(), null); // the first seconds: only the size is shown
  assert.strictEqual(s.secondsLeft(), null);
  s.feed(300e6, 5e9, 3000);
  assert.strictEqual(s.bytesPerSecond(), 100e6);
  assert.strictEqual(s.secondsLeft(), 47);
});

test('a resumed download does not count the bytes it already had as speed', () => {
  const s = createSpeedMeter();
  s.feed(4e9, 5e9, 0);
  s.feed(4.1e9, 5e9, 4000);
  assert.strictEqual(s.bytesPerSecond(), 25e6);
  assert.strictEqual(s.secondsLeft(), 36);
});

test('durations read naturally', () => {
  assert.deepStrictEqual(durationParts(42), { key: '{n} s', values: { n: 42 } });
  assert.deepStrictEqual(durationParts(150), { key: '{n} min', values: { n: 3 } });
  assert.deepStrictEqual(durationParts(3 * 3600 + 120), { key: '{h} h {m} min', values: { h: 3, m: 2 } });
});
