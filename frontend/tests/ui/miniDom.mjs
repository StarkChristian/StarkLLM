// As much of a page as React needs to draw into, without a browser and without another package: elements with their
// children, attributes and text. No layout, no events; chatRedraw.test.mjs uses it.
class Node_ {
  constructor(type, name, doc) { this.nodeType = type; this.nodeName = name; this.ownerDocument = doc; this.childNodes = []; this.parentNode = null; }
  get firstChild() { return this.childNodes[0] || null; }
  get lastChild() { return this.childNodes[this.childNodes.length - 1] || null; }
  get nextSibling() { const all = this.parentNode ? this.parentNode.childNodes : []; return all[all.indexOf(this) + 1] || null; }
  get children() { return this.childNodes.filter((c) => c.nodeType === 1); }
  get firstElementChild() { return this.children[0] || null; }
  get isConnected() { return true; }
  removeChild(c) { this.childNodes.splice(this.childNodes.indexOf(c), 1); c.parentNode = null; return c; }
  insertBefore(c, before) {
    if (c.parentNode) c.parentNode.removeChild(c);
    const at = before ? this.childNodes.indexOf(before) : this.childNodes.length;
    this.childNodes.splice(at, 0, c); c.parentNode = this; return c;
  }
  appendChild(c) { return this.insertBefore(c, null); }
  contains(c) { for (let n = c; n; n = n.parentNode) if (n === this) return true; return false; }
  addEventListener() {}
  removeEventListener() {}
  getRootNode() { return this.ownerDocument || this; }
  get textContent() { return this.nodeType === 3 ? this.nodeValue : this.innerHTML || this.childNodes.map((c) => c.textContent).join(''); }
  set textContent(text) { this.childNodes = []; if (text) this.appendChild(this.ownerDocument.createTextNode(text)); }
}

class Element_ extends Node_ {
  constructor(name, doc, ns) {
    super(1, name.toUpperCase(), doc);
    Object.assign(this, { tagName: name.toUpperCase(), localName: name, namespaceURI: ns, attributes: {}, scrollTop: 0, scrollHeight: 0, clientHeight: 0 });
    this.style = { setProperty() {} };
  }
  setAttribute(k, v) { this.attributes[k] = String(v); }
  getAttribute(k) { return k in this.attributes ? this.attributes[k] : null; }
  removeAttribute(k) { delete this.attributes[k]; }
  hasAttribute(k) { return k in this.attributes; }
  getBoundingClientRect() { return { top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0 }; }
  getClientRects() { return []; }
  querySelectorAll() { return []; }
  querySelector() { return null; }
  closest() { return null; }
  focus() {}
  scrollTo() {}
}

/** Puts a window and a document into globalThis and gives the element to draw into. */
export function miniPage() {
  const html = 'http://www.w3.org/1999/xhtml';
  const doc = new Node_(9, '#document', null);
  Object.assign(doc, {
    createElement: (name) => new Element_(name, doc, html),
    createElementNS: (ns, name) => new Element_(name, doc, ns),
    createTextNode: (text) => Object.assign(new Node_(3, '#text', doc), { nodeValue: text, data: text }),
    createComment: () => new Node_(8, '#comment', doc),
    querySelector: () => null, querySelectorAll: () => [], getElementById: () => null,
  });
  doc.documentElement = doc.appendChild(doc.createElement('html'));
  doc.documentElement.dir = 'ltr';
  doc.body = doc.documentElement.appendChild(doc.createElement('body'));
  doc.head = doc.createElement('head');
  doc.activeElement = doc.body;
  const store = new Map();
  const box = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) };
  const win = {
    document: doc, localStorage: box, sessionStorage: box, location: { search: '', href: 'http://localhost/', protocol: 'http:' },
    addEventListener() {}, removeEventListener() {}, matchMedia: () => ({ matches: false, addEventListener() {}, removeEventListener() {} }), getSelection: () => null,
    requestAnimationFrame: (f) => setTimeout(f, 0), cancelAnimationFrame: clearTimeout, HTMLIFrameElement: class {}, HTMLElement: Element_,
    ResizeObserver: class { observe() {} disconnect() {} }, MutationObserver: class { observe() {} disconnect() {} },
    fetch: async () => new Response('{}', { status: 200 }),
  };
  for (const [k, v] of Object.entries({ ...win, window: globalThis })) Object.defineProperty(globalThis, k, { value: v, configurable: true, writable: true });
  return doc.body.appendChild(doc.createElement('div'));
}
